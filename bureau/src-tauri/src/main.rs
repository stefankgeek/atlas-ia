//! Fenêtre de bureau d'Atlas IA.
//!
//! L'exécutable est placé à la racine du dossier d'Atlas (à côté de DEMARRER.bat). Il :
//! 1. affiche un écran de chargement ;
//! 2. lance `pythonw -m atlas.updater gui` (mise à jour proposée dans une boîte de dialogue) et affiche
//!    son avancement, écrit dans `_backups/avancement.json` ;
//! 3. démarre le serveur local d'Atlas sur 127.0.0.1, sans navigateur et sans console ;
//! 4. affiche l'interface dans sa propre fenêtre ;
//! 5. arrête le serveur (et ses processus enfants) quand la fenêtre est fermée.
//! Une seule fenêtre peut être ouverte à la fois (voir `instance.rs`).
//! Les messages de Python sont écrits dans `atlas-bureau.log`.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

#[cfg(windows)]
mod instance;

use std::fs::OpenOptions;
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use tauri::{Manager, RunEvent, Url, WebviewWindow, WindowEvent};

/// Code de sortie du serveur quand un autre Atlas utilise déjà les mêmes données (atlas/instance.py).
const ALREADY_RUNNING: i32 = 23;

struct Server(Mutex<Option<Child>>);
/// Vrai pendant la recherche ou l'installation d'une mise à jour.
static UPDATING: AtomicBool = AtomicBool::new(false);
static CLOSE_ASKED: AtomicBool = AtomicBool::new(false);

fn app_dir() -> PathBuf {
    std::env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(Path::to_path_buf))
        .unwrap_or_else(|| PathBuf::from("."))
}

fn python(dir: &Path) -> PathBuf {
    let scripts = dir.join(".venv").join("Scripts");
    let windowless = scripts.join("pythonw.exe");
    if windowless.exists() {
        windowless
    } else {
        scripts.join("python.exe")
    }
}

fn log_output(dir: &Path) -> Stdio {
    OpenOptions::new()
        .create(true)
        .append(true)
        .open(dir.join("atlas-bureau.log"))
        .map(Stdio::from)
        .unwrap_or_else(|_| Stdio::null())
}

fn command(program: &Path, dir: &Path) -> Command {
    let mut c = Command::new(program);
    c.current_dir(dir).stdout(log_output(dir)).stderr(log_output(dir));
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        c.creation_flags(CREATE_NO_WINDOW);
    }
    c
}

fn free_port() -> u16 {
    TcpListener::bind("127.0.0.1:0")
        .and_then(|l| l.local_addr())
        .map(|a| a.port())
        .unwrap_or(8765)
}

/// Thème choisi dans « Apparence & mode », donné à l'écran de chargement dans son adresse : il s'affiche dès la première image.
fn loading_page() -> String {
    let theme = std::env::var_os("LOCALAPPDATA")
        .and_then(|d| std::fs::read(Path::new(&d).join("Atlas IA Local").join("interface.json")).ok())
        .and_then(|b| serde_json::from_slice::<serde_json::Value>(&b).ok())
        .and_then(|c| c["theme"].as_str().map(str::to_owned))
        .filter(|t| t != "auto" && t.bytes().all(|b| b.is_ascii_lowercase()));
    match theme {
        Some(t) => format!("index.html#{t}"),
        None => "index.html".into(),
    }
}

fn show(win: &WebviewWindow, text: &str, done: bool) {
    let msg = serde_json::to_string(text).unwrap_or_default();
    let _ = win.eval(&format!("avancement({msg},null,{done})"));
}

/// Recherche et installe une mise à jour. Chaque étape écrite par `atlas/updater.py` est affichée aussitôt.
fn update(win: &WebviewWindow, dir: &Path, py: &Path) {
    let file = dir.join("_backups").join("avancement.json");
    let _ = std::fs::remove_file(&file); // reste d'une mise à jour précédente
    let Ok(mut child) = command(py, dir).args(["-m", "atlas.updater", "gui"]).spawn() else {
        return;
    };
    let mut last = String::new();
    while let Ok(None) = child.try_wait() {
        if let Ok(now) = std::fs::read_to_string(&file) {
            if now != last {
                if let Ok(step) = serde_json::from_str::<serde_json::Value>(&now) {
                    let _ = win.eval(&format!("avancement({},{})", step["text"], step["percent"]));
                    last = now;
                }
            }
        }
        thread::sleep(Duration::from_millis(200));
    }
    let _ = std::fs::remove_file(&file);
}

fn stop_server(child: &mut Child) {
    #[cfg(windows)]
    {
        // Arrête aussi les processus lancés par le serveur (moteurs, nœuds).
        use std::os::windows::process::CommandExt;
        let _ = Command::new("taskkill")
            .args(["/PID", &child.id().to_string(), "/T", "/F"])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .creation_flags(0x0800_0000)
            .status();
    }
    let _ = child.kill();
    let _ = child.wait();
}

fn start(win: WebviewWindow) {
    let dir = app_dir();
    let py = python(&dir);
    if !py.exists() {
        show(&win, "Python d'Atlas est introuvable. Lance « Réparer l'installation » (INSTALLER.bat), puis rouvre Atlas.", true);
        return;
    }
    // Les éventuelles questions de mise à jour s'affichent dans des boîtes de dialogue Windows.
    UPDATING.store(true, Ordering::SeqCst);
    update(&win, &dir, &py);
    UPDATING.store(false, Ordering::SeqCst);
    show(&win, "Démarrage d'Atlas…", false);

    while !serve(&win, &dir, &py) {}
}

/// Démarre le serveur et affiche l'interface. Faux s'il faut réessayer, après avoir fermé un autre Atlas.
fn serve(win: &WebviewWindow, dir: &Path, py: &Path) -> bool {
    let port = free_port();
    let child = match command(py, dir)
        .args(["lancer.py", "--no-browser", "--port", &port.to_string()])
        .spawn()
    {
        Ok(c) => c,
        Err(e) => {
            show(win, &format!("Impossible de démarrer Atlas : {e}"), true);
            return true;
        }
    };
    #[cfg(windows)]
    instance::bind(&child);
    let app = win.app_handle().clone();
    *app.state::<Server>().0.lock().unwrap() = Some(child);

    let addr = SocketAddr::from(([127, 0, 0, 1], port));
    let started = Instant::now();
    while started.elapsed() < Duration::from_secs(180) {
        if TcpStream::connect_timeout(&addr, Duration::from_millis(300)).is_ok() {
            if let Ok(url) = Url::parse(&format!("http://127.0.0.1:{port}/")) {
                let _ = win.navigate(url);
            }
            return true;
        }
        if let Some(c) = app.state::<Server>().0.lock().unwrap().as_mut() {
            if let Ok(Some(status)) = c.try_wait() {
                if status.code() == Some(ALREADY_RUNNING) {
                    if close_other_server(dir, py) {
                        return false;
                    }
                    show(win, "Atlas est déjà ouvert ailleurs, en mode console ou en arrière-plan.", true);
                    return true;
                }
                show(win, "Atlas s'est arrêté pendant le démarrage. Les détails sont dans atlas-bureau.log.", true);
                return true;
            }
        }
        thread::sleep(Duration::from_millis(300));
    }
    show(win, "Atlas ne répond pas. Les détails sont dans atlas-bureau.log.", true);
    true
}

/// Un serveur d'Atlas sans cette fenêtre (mode console, reste d'un plantage) : propose de le fermer.
fn close_other_server(dir: &Path, py: &Path) -> bool {
    #[cfg(windows)]
    if !instance::ask("Atlas tourne déjà en mode console ou en arrière-plan.\n\nLe fermer et continuer ici ?") {
        return false;
    }
    command(py, dir)
        .args(["-m", "atlas.instance", "fermer"])
        .status()
        .is_ok_and(|s| s.success())
}

/// Fenêtre de surveillance « Atlas Neural Live » : `Atlas-IA.exe --neural-live PORT`, lancée par le serveur d'Atlas.
/// Elle n'a ni serveur, ni mise à jour, ni verrou : elle montre une page de l'Atlas déjà ouvert et se ferme avec lui.
fn neural_live(port: u16) {
    let mut context = tauri::generate_context!();
    if let (Some(win), Ok(url)) = (
        context.config_mut().app.windows.first_mut(),
        Url::parse(&format!("http://127.0.0.1:{port}/neural")),
    ) {
        win.url = tauri::WebviewUrl::External(url);
        win.title = "Atlas Neural Live".into();
        win.min_width = Some(520.0);
        win.min_height = Some(420.0);
    }
    if let Err(e) = tauri::Builder::default().run(context) {
        eprintln!("Atlas Neural Live : {e}");
    }
}

fn main() {
    // Seulement un numéro de port : cette fenêtre ne peut ouvrir que ce PC, jamais une autre adresse.
    let mut args = std::env::args().skip(1);
    // black_box garde ce texte entier dans le programme : le serveur l'y cherche pour savoir si cette version connaît
    // l'option (atlas/neural_live/fenetre.py). Sans lui, le compilateur le découpe et il devient introuvable.
    let option: &str = std::hint::black_box("--neural-live");
    if args.next().as_deref() == Some(option) {
        if let Some(port) = args.next().and_then(|p| p.parse::<u16>().ok()) {
            neural_live(port);
        }
        return;
    }
    #[cfg(windows)]
    if !instance::acquire() {
        return;
    }
    let mut context = tauri::generate_context!();
    if let Some(win) = context.config_mut().app.windows.first_mut() {
        win.url = tauri::WebviewUrl::App(loading_page().into());
    }
    let app = tauri::Builder::default()
        .manage(Server(Mutex::new(None)))
        .setup(|app| {
            let win = app
                .get_webview_window("main")
                .expect("fenêtre principale absente");
            thread::spawn(move || start(win));
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { api, .. } = event {
                // Fermer en pleine mise à jour la laisserait continuer sans fenêtre : demander une confirmation.
                if UPDATING.load(Ordering::SeqCst) && !CLOSE_ASKED.swap(true, Ordering::SeqCst) {
                    api.prevent_close();
                    if let Some(win) = window.app_handle().get_webview_window("main") {
                        show(&win, "Une mise à jour est peut-être en cours : attends la fin. Pour fermer quand même, clique encore une fois sur la croix.", false);
                    }
                }
            }
        })
        .build(context)
        .expect("impossible de créer la fenêtre Atlas");
    app.run(|handle, event| {
        if let RunEvent::Exit = event {
            if let Some(mut child) = handle.state::<Server>().0.lock().unwrap().take() {
                stop_server(&mut child);
            }
        }
    });
}
