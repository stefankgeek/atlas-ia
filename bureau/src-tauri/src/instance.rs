//! Une seule fenêtre d'Atlas à la fois.
//!
//! Un verrou nommé de Windows (mutex) est tenu tant qu'Atlas est ouvert ; Windows le libère toujours à la fin du
//! programme, même après un plantage. Un second lancement ramène la fenêtre existante au premier plan. Si cette
//! fenêtre est absente ou figée, Atlas propose de fermer l'ancien : l'utilisateur n'est jamais bloqué dehors.
use std::os::windows::io::AsRawHandle;
use std::os::windows::process::CommandExt;
use std::process::{Child, Command, Stdio};
use std::ptr::{null, null_mut};
use std::thread;
use std::time::Duration;

use windows_sys::core::BOOL;
use windows_sys::Win32::Foundation::{CloseHandle, GetLastError, ERROR_ALREADY_EXISTS, HWND, LPARAM};
use windows_sys::Win32::System::JobObjects::{
    AssignProcessToJobObject, CreateJobObjectW, JobObjectExtendedLimitInformation, SetInformationJobObject,
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION, JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
};
use windows_sys::Win32::System::Threading::{
    CreateMutexW, OpenProcess, QueryFullProcessImageNameW, PROCESS_QUERY_LIMITED_INFORMATION,
};
use windows_sys::Win32::UI::WindowsAndMessaging::{
    EnumWindows, GetWindowTextW, GetWindowThreadProcessId, IsHungAppWindow, IsIconic, IsWindowVisible, MessageBoxW,
    SetForegroundWindow, ShowWindow, IDYES, MB_ICONQUESTION, MB_SETFOREGROUND, MB_TOPMOST, MB_YESNO, SW_RESTORE,
};

const LOCK: &str = "Local\\fr.atlas.ia.local.fenetre";
const TITLE: &str = "Atlas IA";

fn wide(text: &str) -> Vec<u16> {
    text.encode_utf16().chain(std::iter::once(0)).collect()
}

/// Prend le verrou, gardé jusqu'à la fin du programme. Faux si un autre Atlas le tient.
fn try_lock() -> bool {
    let name = wide(LOCK);
    unsafe {
        let handle = CreateMutexW(null(), 0, name.as_ptr());
        let taken = GetLastError() == ERROR_ALREADY_EXISTS;
        if handle.is_null() {
            return true; // verrou impossible à créer : mieux vaut ouvrir Atlas que le refuser
        }
        if taken {
            CloseHandle(handle);
        }
        !taken
    }
}

fn is_atlas(pid: u32) -> bool {
    unsafe {
        let process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid);
        if process.is_null() {
            return false;
        }
        let mut buffer = [0u16; 1024];
        let mut len = buffer.len() as u32;
        let ok = QueryFullProcessImageNameW(process, 0, buffer.as_mut_ptr(), &mut len);
        CloseHandle(process);
        // « Atlas-IA.exe », ou « Atlas-IA.exe.ancien » après une ancienne mise à jour.
        ok != 0
            && String::from_utf16_lossy(&buffer[..len as usize])
                .rsplit('\\')
                .next()
                .is_some_and(|name| name.to_lowercase().starts_with("atlas-ia.exe"))
    }
}

unsafe extern "system" fn visit(hwnd: HWND, out: LPARAM) -> BOOL {
    let mut title = [0u16; 64];
    let len = GetWindowTextW(hwnd, title.as_mut_ptr(), title.len() as i32);
    if IsWindowVisible(hwnd) != 0 && String::from_utf16_lossy(&title[..len.max(0) as usize]) == TITLE {
        let mut pid = 0;
        GetWindowThreadProcessId(hwnd, &mut pid);
        if pid != std::process::id() && is_atlas(pid) {
            *(out as *mut HWND) = hwnd;
            return 0; // trouvé : arrêter la recherche
        }
    }
    1
}

/// Ramène la fenêtre d'Atlas au premier plan. Faux si elle est absente ou figée.
fn show_existing() -> bool {
    let mut hwnd: HWND = null_mut();
    unsafe {
        EnumWindows(Some(visit), &mut hwnd as *mut HWND as LPARAM);
        if hwnd.is_null() || IsHungAppWindow(hwnd) != 0 {
            return false;
        }
        if IsIconic(hwnd) != 0 {
            ShowWindow(hwnd, SW_RESTORE);
        }
        SetForegroundWindow(hwnd);
    }
    true
}

pub fn ask(text: &str) -> bool {
    let flags = MB_YESNO | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND;
    unsafe { MessageBoxW(null_mut(), wide(text).as_ptr(), wide(TITLE).as_ptr(), flags) == IDYES }
}

/// Ferme les autres Atlas-IA.exe et tout ce qu'ils ont lancé.
fn close_others() {
    let _ = Command::new("taskkill")
        .args(["/F", "/T", "/IM", "Atlas-IA.exe", "/FI", &format!("PID ne {}", std::process::id())])
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .creation_flags(0x0800_0000)
        .status();
}

/// Vrai si cet Atlas peut s'ouvrir, faux s'il doit s'effacer devant celui qui est déjà ouvert.
pub fn acquire() -> bool {
    loop {
        // Quelques essais : l'autre Atlas est peut-être en train de s'ouvrir ou de se fermer.
        for _ in 0..15 {
            if try_lock() {
                return true;
            }
            if show_existing() {
                return false;
            }
            thread::sleep(Duration::from_millis(300));
        }
        if !ask("Atlas est déjà lancé, mais sa fenêtre est absente ou ne répond plus.\n\nLe fermer et rouvrir Atlas ?") {
            return false;
        }
        close_others();
    }
}

/// Lie le serveur à cette fenêtre : Windows l'arrête avec elle, même si la fenêtre plante.
pub fn bind(child: &Child) {
    unsafe {
        let job = CreateJobObjectW(null(), null());
        if job.is_null() {
            return;
        }
        let mut info: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = std::mem::zeroed();
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        let size = std::mem::size_of_val(&info) as u32;
        if SetInformationJobObject(job, JobObjectExtendedLimitInformation, &info as *const _ as *const _, size) != 0 {
            AssignProcessToJobObject(job, child.as_raw_handle());
        }
        // Le job n'est volontairement pas refermé : il vit aussi longtemps que cette fenêtre.
    }
}
