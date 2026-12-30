"""Range les skills et les agents par grand thème, pour qu'une bibliothèque de plusieurs milliers de fiches reste lisible.

Le thème vient des mots du nom et de la catégorie de la fiche. Rien n'est deviné au-delà : sans mot reconnu, la fiche va dans « Autres ».
"""
import functools
import re
import unicodedata

# (identifiant, nom affiché, mots). À égalité, le premier thème de la liste gagne : du plus précis au plus général.
THEMES = (
    ("jeux", "Jeux vidéo", "game games gamedev godot unity unreal defold love2d phaser roblox fivem fastmp sixm gta gta5 gta6 gta6xel xel jeu jeux monogame bevy pygame sprite minecraft"),
    ("electronique", "Électronique et objets", "esp32 arduino pcb kicad electronique electronics iot firmware embedded hardware sensor circuit robotics raspberry plc stm32"),
    ("securite", "Sécurité", "security secure securite pentest vulnerability vulnerabilities exploit owasp threat malware forensics attack auth authentication cryptography crypto fuzzing fuzzer burp semgrep codeql hacking audit auditor secrets trailmark handbook privilege injection xss sast"),
    ("ia", "IA et agents", "ai ia llm llms rag prompt prompts prompting agent agents mcp embedding embeddings openai anthropic claude gemini gpt langchain langgraph huggingface hugging ml machine learning orchestration orchestrator subagent subagents multi model models memory conversation context autonomie coherence evals evaluation fal comfyui"),
    ("mobile", "Applications mobiles", "mobile android ios swift swiftui kotlin flutter expo native iphone app-store macos"),
    ("donnees", "Données et bases", "data database databases sql postgres postgresql mysql mongodb redis sqlite analytics analyst scientist etl spark dbt snowflake pandas bigquery supabase firebase prisma warehouse visualization excel xlsx csv"),
    ("serveurs", "Serveurs et cloud", "devops cloud aws azure gcp kubernetes k8s docker terraform infrastructure deployment deploy ci cd cicd pipeline helm linux bash shell powershell sre observability monitoring network networking server servers cloudflare vercel grafana prometheus gitops ansible nginx incident"),
    ("tests", "Tests et qualité", "test tests testing tdd qa quality debug debugging debugger review reviewer playwright cypress jest pytest lint refactor refactoring verification e2e bug bugs benchmark performance"),
    ("design", "Design et interface", "design designer ui ux looks css tailwind figma animation accessibility a11y theme typography style styles brand branding layout color canvas art motion wireframe"),
    ("web", "Sites et pages web", "web frontend react nextjs next vue nuxt angular svelte html javascript typescript wordpress website landing browser astro shopify node nodejs express"),
    ("marketing", "Marketing et contenu", "marketing seo content copywriting copy social ads ad advertising campaign email newsletter blog brand cro growth instagram linkedin tiktok twitter youtube writer writing sales launch podcast audience"),
    ("medias", "Image, son et vidéo", "image images video audio media music photo voice speech transcription ffmpeg remotion subtitle threejs 3d blender"),
    ("affaires", "Entreprise et finance", "business finance financial accounting legal compliance product manager management project startup investor strategy strategic pricing hr hiring advisor ceo cto cfo coo ciso cmo executive board customer support crm invoice tax contract stripe payment payments trading risk regulatory iso gdpr qms ra commercial odoo salesforce"),
    ("documents", "Documents et recherche", "document documents documentation docs doc pdf docx word pptx slides presentation readme research researcher scientific paper papers academic wiki notes obsidian notion knowledge translation summary report writer literature citation bio biology chemistry medical health"),
    ("organisation", "Organisation et automatisation", "automation workflow workflows plan planning planner plans task tasks todo productivity git github gitlab commit pr scrum agile kanban jira linear slack zapier n8n make schedule calendar gmail google composio bundle"),
    ("code", "Programmation", "development developer programming code coding python java rust go golang c cpp csharp dotnet net php laravel symfony ruby rails scala elixir haskell perl lua julia backend api apis graphql rest architecture architect engineering engineer software framework django fastapi flask spring microservices algorithm language languages"),
)
OTHER = ("autres", "Autres")
NAMES = {**{t[0]: t[1] for t in THEMES}, OTHER[0]: OTHER[1]}
WORDS = {}
for _rank, (_id, _name, _words) in enumerate(THEMES):
    for _word in _words.split():
        WORDS.setdefault(_word, []).append((_rank, _id))


def words(text):
    plain = "".join(c for c in unicodedata.normalize("NFD", str(text).lower()) if unicodedata.category(c) != "Mn")
    return re.findall(r"[a-z0-9]+", plain)


@functools.lru_cache(maxsize=20000)
def theme(name, category=""):
    """Identifiant du thème : un mot du nom compte trois fois plus qu'un mot de la catégorie."""
    points = {}
    for text, value in ((name, 3), (category, 1)):
        for word in set(words(text)):
            for rank, ident in WORDS.get(word, ()):
                points[rank, ident] = points.get((rank, ident), 0) + value
    return min(points, key=lambda k: (-points[k], k[0]))[1] if points else OTHER[0]
