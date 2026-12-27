/// Fichiers partagés avec l'interface d'Atlas : l'écran de chargement a les mêmes thèmes et le même logo animé.
const PARTAGES: [&str; 3] = ["themes.css", "logo-anime.css", "favicon.svg"];

fn main() {
    for name in PARTAGES {
        let source = format!("../../Atlas_Transfert_Claude/atlas/static/{name}");
        println!("cargo:rerun-if-changed={source}");
        std::fs::copy(&source, format!("../ui/{name}")).unwrap_or_else(|e| panic!("{source} : {e}"));
    }
    tauri_build::build()
}
