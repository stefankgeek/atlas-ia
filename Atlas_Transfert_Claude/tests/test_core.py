import base64
import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.assistant import calculate, clean_query, reply
from atlas.memory import Memory, decode_file
from atlas.ollama import model_is_local, environment
from atlas.web import HTMLText, WebError, public_target, urls_in, research


class CalcTests(unittest.TestCase):
    def test_arithmetic(self):
        self.assertEqual(calculate("(23*4)+10"), 102)
        self.assertEqual(calculate("2**10"), 1024)
    def test_no_execution(self):
        for expression in ("__import__('os')", "2**1000", "[1,2]", "(lambda: 7)()"):
            with self.assertRaises((ValueError, SyntaxError)):
                calculate(expression)
    def test_secret_filter(self):
        self.assertEqual(clean_query("python   documentation"),"python documentation")
        self.assertEqual(clean_query("user@example.com"),"")


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = Memory(Path(self.tmp.name)/"data.sqlite3")
    def tearDown(self):
        self.tmp.cleanup()
    def test_persistence(self):
        chat=self.m.new_chat()
        self.m.add_exchange(chat,"Bonjour","Salut",{"sources":[]})
        m2=Memory(self.m.db)
        self.assertEqual(m2.messages(chat)[1]["content"],"Salut")
        self.assertEqual(m2.list_chats()[0]["title"],"Bonjour")
        m2.delete_chat(chat)
        self.assertEqual(m2.messages(chat),[])
    def test_souvenirs_utiles_seulement(self):
        self.m.add_note("Web : ESP32", "Le téléphone se connecte au serveur web de l'ESP32", "web automatique")
        self.m.add_note("Wifi de la maison", "Le mot de passe est tulipe")
        titles = lambda q: [r["title"] for r in self.m.relevant(q)]
        for big in (False, True):                                   # recherche simple, puis index plein texte
            if big:
                for i in range(260):
                    self.m.add_note(f"Web : page {i}", f"Le joueur {i} sur le serveur, téléphone du jeu", "web automatique")
            self.assertEqual(titles("raconte une histoire de téléphone"), [])
            self.assertEqual(titles("bonjour, comment vas-tu ?"), [])
            self.assertEqual(titles("quel est mon mot de passe wifi ?"), ["Wifi de la maison"])
            self.assertEqual(titles("un serveur web avec un esp32"), ["Web : ESP32"])
    def test_note_and_retrieve(self):
        note=self.m.add_note("Programmation Arduino","Arduino utilise des microcontrôleurs AVR.")
        self.assertEqual(self.m.retrieve("Arduino microcontrôleurs")[0]["id"],note)
        self.m.update_note(note,"Python","Le langage Python utilise l'indentation.")
        self.assertFalse(self.m.retrieve("Arduino"))
        self.assertEqual(self.m.retrieve("Python")[0]["id"],note)
        self.m.delete_note(note)
        self.assertEqual(self.m.list_notes(),[])
    def test_import_languages(self):
        for name in ("config.toml","arithmetique.f90","fpga.vhd","source.cs","code.xyz"):
            n,t=decode_file({"name":name,"data":base64.b64encode("héllo code".encode()).decode()})
            self.assertEqual(n,name)
            self.assertEqual(t,"héllo code")
        with self.assertRaises(ValueError):
            decode_file({"name":"bad.exe","data":base64.b64encode(b"\x00\x01\x02").decode()})


class WebTests(unittest.TestCase):
    def test_private_and_bad_targets(self):
        for url in ("file:///etc/passwd","http://127.0.0.1/","http://[::1]/","http://192.168.0.1/","http://169.254.169.254/","https://example.com:444/","http://user:pass@example.com/"):
            with self.assertRaises(WebError,msg=url):
                public_target(url)
    @patch("atlas.web.socket.getaddrinfo")
    def test_public_dns(self,mock):
        mock.return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,"",("8.8.8.8",443))]
        self.assertEqual(public_target("https://example.com/x")[2],["8.8.8.8"])
        mock.return_value.append((socket.AF_INET,socket.SOCK_STREAM,6,"",("127.0.0.1",443)))
        with self.assertRaises(WebError):
            public_target("https://example.com/x")
    def test_extract(self):
        p=HTMLText()
        p.feed("<html><title>Titre</title><script>SECRET</script><nav>Menu</nav><main><p>Bonjour le monde</p></main></html>")
        self.assertEqual(p.title,"Titre")
        self.assertIn("Bonjour le monde",p.result())
        self.assertNotIn("SECRET",p.result())
        self.assertNotIn("Menu",p.result())
    def test_urls(self):
        self.assertEqual(urls_in("lis https://example.com/test."),["https://example.com/test"])
    @patch("atlas.web.read_page")
    @patch("atlas.web.search")
    def test_research(self,search,read):
        search.return_value=[{"url":"https://example.com","title":"Extrait","text":"snippet","kind":"extrait"}]
        read.return_value={"url":"https://example.com","title":"Page","text":"Contenu","kind":"page"}
        sources,warnings=research("test")
        self.assertEqual(sources[0]["kind"],"page")
        self.assertFalse(warnings)
        read.side_effect=WebError("bloqué")
        sources,warnings=research("test")
        self.assertEqual(sources[0]["kind"],"extrait")
        self.assertTrue(warnings)


class FakeEngine:
    def __init__(self):
        self.calls=[]
    def tags(self):
        return ["qwen2.5:7b"]
    def chat(self,model,messages,json_mode=False,**options):
        self.calls.append((model,messages,json_mode))
        return json.dumps({"search":True,"query":"python documentation"}) if json_mode else "Réponse [S1]"


class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.m=Memory(Path(self.tmp.name)/"db")
        self.engine=FakeEngine()
        self.cid=self.m.new_chat()
    def tearDown(self):
        self.tmp.cleanup()
    @patch("atlas.assistant.research")
    def test_offline(self,r):
        self.m.add_note("Python","Python est un langage.")
        answer,meta=reply(self.engine,self.m,self.cid,"Explique Python","qwen2.5:7b","off","code")
        self.assertFalse(r.called)
        self.assertEqual(len(self.engine.calls),1)
        self.assertIn("Mode développeur",self.engine.calls[-1][1][0]["content"])
        self.assertTrue(meta["memory"])
    @patch("atlas.assistant.research")
    def test_web(self,r):
        r.return_value=([{"url":"https://example.com","title":"Documentation","text":"Données","kind":"page"}],[])
        answer,meta=reply(self.engine,self.m,self.cid,"Recherche Python","qwen2.5:7b","on")
        self.assertTrue(r.called)
        self.assertEqual(meta["query"],"python documentation")
        self.assertEqual(meta["sources"][0]["id"],"S1")
        self.assertIn("Données",self.engine.calls[-1][1][-1]["content"])
    def test_calc_no_model(self):
        answer,meta=reply(self.engine,self.m,self.cid,"= 5+7","","off")
        self.assertEqual(answer,"Résultat : 12")
        self.assertFalse(self.engine.calls)
    def test_cloud(self):
        self.assertTrue(model_is_local({"name":"qwen2.5:7b"}))
        self.assertFalse(model_is_local({"name":"foo:cloud"}))
        self.assertFalse(model_is_local({"name":"foo","remote_host":"https://example.com"}))
        self.assertEqual(environment()["OLLAMA_NO_CLOUD"],"1")


if __name__=="__main__":
    unittest.main()
