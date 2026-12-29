import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from atlas.server import AppServer, Handler, State


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        with patch("atlas.ollama.hardware",return_value={"ram":16,"gpu":[],"recommended":"qwen2.5:7b"}):
            cls.state=State(Path(cls.tmp.name))
        cls.srv=AppServer(("127.0.0.1",0),Handler)
        cls.srv.state=cls.state
        cls.port=cls.srv.server_port
        cls.thread=threading.Thread(target=cls.srv.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close(); cls.thread.join(); cls.state.close()
        cls.tmp.cleanup()

    def call(self,path,body=None,token=True,origin=True):
        conn=http.client.HTTPConnection("127.0.0.1",self.port,timeout=5)
        headers={}
        if token: headers["X-Local-Token"]=self.state.token
        if body is not None:
            headers["Content-Type"]="application/json"
            if origin: headers["Origin"]=f"http://127.0.0.1:{self.port}"
        conn.request("GET" if body is None else "POST",path,body=json.dumps(body) if body is not None else None,headers=headers)
        resp=conn.getresponse(); result=(resp.status,resp.read(),resp.getheader("Content-Type"))
        conn.close()
        return result

    def test_static(self):
        status,body,kind=self.call("/",token=False)
        self.assertEqual(status,200)
        self.assertIn(self.state.token.encode(),body)
        self.assertEqual(self.call("/app.js")[2],"application/javascript; charset=utf-8")

    def test_icones(self):
        # v0.8.9 : favicon « A. » servi sans jeton, et icônes SVG du menu toutes définies.
        status,body,kind=self.call("/favicon.svg",token=False)
        self.assertEqual((status,kind),(200,"image/svg+xml"))
        self.assertIn(b"<svg",body)
        page=self.call("/",token=False)[1].decode("utf-8")
        import re
        utilisees=set(re.findall(r'href="#i-([a-z0-9-]+)"',page))
        js=(Path(__file__).parents[1]/"atlas"/"static"/"app.js").read_text(encoding="utf-8")
        utilisees|=set(re.findall(r'icon(?:Button)?\("([a-z0-9-]+)"',js))|{"pin","folder"}
        definies=set(re.findall(r'<symbol id="i-([a-z0-9-]+)"',page))
        self.assertTrue(utilisees)
        self.assertEqual(utilisees-definies,set())
        self.assertNotIn('class="nav-icon">',page)

    def test_resultat_de_mise_a_jour(self):
        from atlas import updater
        with tempfile.TemporaryDirectory() as tmp, patch.object(updater,"_result_file",return_value=Path(tmp)/"r.json"):
            self.assertEqual(json.loads(self.call("/api/update")[1]),{})
            updater.write_result(tmp,{"state":"avertissement","version":updater.__version__,"warnings":["Examen"]})
            self.assertEqual(json.loads(self.call("/api/update")[1])["warnings"],["Examen"])
            self.assertEqual(self.call("/api/update/seen",{})[0],200)
            self.assertEqual(json.loads(self.call("/api/update")[1]),{})

    def test_auth(self):
        self.assertEqual(self.call("/api/chats",token=False)[0],403)
        self.assertEqual(self.call("/api/chats/new",{},origin=False)[0],403)

    def test_refus_lisible_malgre_un_corps_envoye(self):
        """Refuser sans attendre le corps coupait la connexion avant la réponse, surtout sous Windows : la mise à jour s'annulait parfois pour rien."""
        import select
        import socket
        with socket.create_connection(("127.0.0.1",self.port),timeout=10) as s:
            s.sendall(f"POST /api/chats/new HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\nContent-Type: application/json\r\nContent-Length: 2\r\n\r\n".encode())
            # Comme http.client, le corps part après l'en-tête : Atlas doit l'attendre avant de refuser.
            self.assertEqual(select.select([s],[],[],.3)[0],[])
            s.sendall(b"{}")
            got=b""
            while part:=s.recv(4096):
                got+=part
        self.assertIn(b" 403 ",got.split(b"\r\n")[0])
        with socket.create_connection(("127.0.0.1",self.port),timeout=10) as s:       # corps annoncé, jamais envoyé : pas d'attente sans fin
            s.sendall(f"POST /api/chats/new HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\nContent-Length: 500\r\n\r\n".encode())
            self.assertIn(b" 403 ",s.recv(4096))

    def test_calculator_exchange(self):
        status,body,_=self.call("/api/chats/new",{})
        self.assertEqual(status,200)
        chat=json.loads(body)["id"]
        status,body,_=self.call("/api/chat",{"chat":chat,"message":"= 8*8","model":""})
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body)["answer"],"Résultat : 64")
        stored=json.loads(self.call("/api/messages?id="+str(chat))[1])
        self.assertEqual(stored[1]["content"],"Résultat : 64")

    def test_projets_par_http(self):
        status,body,_=self.call("/api/projects/create",{"name":"Projet HTTP","instructions":"Sois bref."})
        self.assertEqual(status,200)
        pid=json.loads(body)["id"]
        chat=json.loads(self.call("/api/projects/chat/new",{"project":pid})[1])["id"]
        status,body,_=self.call("/api/chat",{"chat":chat,"message":"= 2+3","model":""})
        self.assertEqual(json.loads(body)["answer"],"Résultat : 5")
        got=json.loads(self.call("/api/project?id="+str(pid))[1])
        self.assertEqual([c["id"] for c in got["chats"]],[chat])
        self.assertEqual(self.call("/api/projects/inconnu",{})[0],400)
        exported=json.loads(self.call("/api/project/export?id="+str(pid))[1])
        self.assertTrue(exported["name"].endswith(".zip"))

    def test_catalogue_and_rig_auth(self):
        self.assertEqual(self.call("/api/catalogue",token=False)[0],403)
        status,body,_=self.call("/api/catalogue")
        self.assertEqual(status,200)
        c=json.loads(body);self.assertIn("models",c);self.assertIn("distributed",c)
        self.assertEqual(self.call("/api/catalogue/install",{"id":"auto"})[0],400)
        self.assertEqual(self.call("/api/rig/config",{"bind":"8.8.8.8"})[0],400)
        self.assertEqual(self.call("/api/rig")[0],200)

    def test_notes(self):
        status,body,_=self.call("/api/notes/add",{"title":"Test","text":"Connaissance"})
        self.assertEqual(status,200)
        nid=json.loads(body)["id"]
        self.assertEqual(json.loads(self.call("/api/note?id="+str(nid))[1])["text"],"Connaissance")
        self.assertEqual(self.call("/api/notes/delete",{"id":nid})[0],200)

    def test_skills_api(self):
        self.assertEqual(self.call("/api/skills",token=False)[0],403)
        status,body,_=self.call("/api/skills?kind=agent&filter=builtin")
        self.assertEqual(status,200)
        self.assertGreaterEqual(json.loads(body)["total"],12)
        status,body,_=self.call("/api/skills/save",{"kind":"skill","name":"essai-http","description":"Skill créé par le test HTTP","body":"Corps"})
        self.assertEqual(status,200)
        ident=json.loads(body)["id"]
        self.assertEqual(self.call("/api/skills/toggle",{"id":ident,"enabled":False})[0],200)
        item=json.loads(self.call("/api/skills/item?id="+ident)[1])
        self.assertFalse(item["enabled"])
        self.assertEqual(self.call("/api/skills/save",{"kind":"skill","name":"x","description":"court","body":"b"})[0],400)
        self.assertEqual(self.call("/api/skills/import")[0],200)

if __name__=="__main__":unittest.main()
