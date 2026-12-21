"""Teste de contrato: quem pode mexer no evento — e o caminho feliz continuar inteiro.

Roda o servidor DE VERDADE (FastAPI + SQLite real, em arquivo temporário). Só o motor
facial é dublado, porque ele não muda nada nas regras testadas aqui e pesa 300 MB.

Motivo de existir: o código do evento fica no QR projetado na parede da festa. Antes
disto, qualquer convidado com o código apagava o evento, encerrava a festa, injetava
foto na galeria dos outros e baixava a lista de contatos.

    python tests/test_autorizacao.py
"""
import io, os, sys, tempfile, time, types

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "app", "test_rig"))
os.environ["FOTON_DB"] = os.path.join(tempfile.mkdtemp(), "teste.db")
os.environ["FOTON_ADMINS"] = "chefe@t.com,reservado@t.com"   # o 2o NAO tem conta: testa escalada

# ---- dublês: cv2 e insightface (o resto do pipeline é o real) ----
import numpy as np

_EMB = np.zeros(512, np.float32); _EMB[0] = 1.0          # vetor fixo: selfie casa com a foto

class _FaceFalsa:
    normed_embedding = _EMB

cv2 = types.ModuleType("cv2")
cv2.IMREAD_COLOR = 1
cv2.imdecode = lambda arr, flag: np.zeros((10, 10, 3), np.uint8)
sys.modules["cv2"] = cv2

insightface = types.ModuleType("insightface")
app_mod = types.ModuleType("insightface.app")
class FaceAnalysis:
    def __init__(self, **kw): pass
    def prepare(self, **kw): pass
    def get(self, bgr): return [_FaceFalsa()]
app_mod.FaceAnalysis = FaceAnalysis
insightface.app = app_mod
sys.modules["insightface"] = insightface
sys.modules["insightface.app"] = app_mod

from PIL import Image
from fastapi.testclient import TestClient
import rig

C = TestClient(rig.app)

def jpeg():
    b = io.BytesIO(); Image.new("RGB", (200, 200), (90, 90, 90)).save(b, "JPEG")
    return b.getvalue()

def h(tok):
    return {"Authorization": "Bearer " + tok}

FALHAS = []
def checa(nome, obtido, esperado):
    ok = obtido == esperado
    print(("  ok   " if ok else "  FALHA") + f" {nome}: {obtido} (esperado {esperado})")
    if not ok: FALHAS.append(nome)

# ---------------- cenário ----------------
dona = C.post("/signup", data={"email": "dona@t.com", "senha": "senha123", "nome": "Dona"}).json()["token"]
outra = C.post("/signup", data={"email": "outra@t.com", "senha": "senha123", "nome": "Outra"}).json()["token"]
C.post("/event", data={"code": "FESTA1", "brand": "DONA"}, headers=h(dona))

print("\n[1] Portão: anônimo com o código do QR não faz nada destrutivo")
checa("delete anônimo",  C.post("/event/delete", data={"code": "FESTA1"}).status_code, 401)
checa("close anônimo",   C.post("/event/close",  data={"code": "FESTA1"}).status_code, 401)
checa("ingest anônimo",  C.post("/ingest", data={"event": "FESTA1"}, files={"file": ("f.jpg", jpeg(), "image/jpeg")}).status_code, 401)
checa("contatos anônimo", C.get("/contatos?event=FESTA1").status_code, 401)
checa("photo/delete anônimo", C.post("/photo/delete", data={"event": "FESTA1", "photo_id": "x"}).status_code, 401)

print("\n[2] Portão: outra fotógrafa logada não mexe em evento alheio")
checa("delete de outra",   C.post("/event/delete", data={"code": "FESTA1"}, headers=h(outra)).status_code, 403)
checa("close de outra",    C.post("/event/close",  data={"code": "FESTA1"}, headers=h(outra)).status_code, 403)
checa("ingest de outra",   C.post("/ingest", data={"event": "FESTA1"}, files={"file": ("f.jpg", jpeg(), "image/jpeg")}, headers=h(outra)).status_code, 403)
checa("contatos de outra", C.get("/contatos?event=FESTA1", headers=h(outra)).status_code, 403)

print("\n[3] Caminho feliz da fotógrafa (não pode ter quebrado)")
r = C.post("/ingest", data={"event": "FESTA1"}, files={"file": ("f.jpg", jpeg(), "image/jpeg")}, headers=h(dona))
checa("dona envia foto", r.status_code, 200)
pid = r.json().get("photo_id", "")
checa("rosto detectado", r.json().get("n_faces"), 1)
checa("evento aparece no painel dela", len(C.get("/events", headers=h(dona)).json()["events"]), 1)

print("\n[4] Caminho do convidado — continua aberto (ele não tem conta)")
s = C.post("/selfie", data={"event": "FESTA1", "consent": "true", "nome": "Ana", "contato": "11999"},
           files={"file": ("s.jpg", jpeg(), "image/jpeg")})
checa("selfie sem login", s.status_code, 200)
gid = s.json().get("guest_id", "")
checa("selfie casou com a foto", len(s.json().get("matches", [])), 1)
checa("feed do convidado", C.get(f"/feed?event=FESTA1&guest_id={gid}").status_code, 200)
checa("galeria 'todas'", C.get("/photos?event=FESTA1").status_code, 200)
checa("baixar a foto", C.get(f"/img/FESTA1/{pid}.jpg").status_code, 200)

print("\n[5] Dona vê os contatos; e evento criado pelo ingest nasce COM DONO")
checa("contatos da dona", len(C.get("/contatos?event=FESTA1", headers=h(dona)).json()["contatos"]), 1)
C.post("/ingest", data={"event": "NOVO9"}, files={"file": ("f.jpg", jpeg(), "image/jpeg")}, headers=h(dona))
checa("evento novo tem dono", rig.store.evento("NOVO9")["dono"], "dona@t.com")

print("\n[6] Dona encerra e apaga o próprio evento")
checa("dona encerra", C.post("/event/close",  data={"code": "FESTA1"}, headers=h(dona)).status_code, 200)
checa("dona apaga",   C.post("/event/delete", data={"code": "FESTA1"}, headers=h(dona)).status_code, 200)
# apagado e apagado: antes o /photos RECRIAVA o evento e devolvia lista vazia
checa("sumiu mesmo",  C.get("/photos?event=FESTA1").status_code, 404)

print("\n[7] Freio do login (força bruta) — sem travar quem erra a senha de vez em quando")
for i in range(9):
    C.post("/login", data={"email": "dona@t.com", "senha": "errada"})
checa("9 erros ainda deixam entrar", C.post("/login", data={"email": "dona@t.com", "senha": "senha123"}).status_code, 200)
for i in range(10):
    C.post("/login", data={"email": "dona@t.com", "senha": "errada"})
checa("10 erros seguidos -> freia", C.post("/login", data={"email": "dona@t.com", "senha": "senha123"}).status_code, 429)
rig._tentativas.clear()
checa("passada a janela, volta a entrar", C.post("/login", data={"email": "dona@t.com", "senha": "senha123"}).status_code, 200)

print("\n[8] Torre de controle do admin")
checa("fotógrafa comum não vê a saúde", C.get("/admin/saude", headers=h(dona)).status_code, 403)
checa("anônimo não vê", C.get("/admin/saude").status_code, 403)
# o admin NAO nasce por /signup (ver [16]): a conta tem que pre-existir no banco
rig.store.cria_conta("chefe@t.com", "senha123", "Chefe")
chefe = C.post("/login", data={"email": "chefe@t.com", "senha": "senha123"}).json()["token"]
r = C.get("/admin/saude", headers=h(chefe))
checa("admin vê", r.status_code, 200)
s = r.json()
checa("tem as seções que importam", sorted(s.keys()),
      ["alertas", "backup", "disco", "fila", "negocio", "servidor"])
checa("uptime do processo é número", isinstance(s["servidor"]["uptime_processo_h"], float), True)
checa("fila de fotos do FTP responde", isinstance(s["fila"]["fotos_ftp_aguardando"], (int, type(None))), True)
checa("sem backup vira alerta", "SEM BACKUP" in s["alertas"], True)

print("\n[9] A faixa do evento responde 'está chegando?'")
C.post("/event", data={"code": "FESTA9", "brand": "D"}, headers=h(dona))
st = C.get("/stats?event=FESTA9", headers=h(dona)).json()
checa("sem foto ainda -> tempo nulo", st["ultima_foto_s"], None)
checa("dona vê a fila do FTP", "aguardando" in st, True)
C.post("/ingest", data={"event": "FESTA9"}, files={"file": ("f.jpg", jpeg(), "image/jpeg")}, headers=h(dona))
checa("depois da foto, o tempo é pequeno", C.get("/stats?event=FESTA9", headers=h(dona)).json()["ultima_foto_s"] < 5, True)
checa("anônimo NÃO vê a fila", "aguardando" in C.get("/stats?event=FESTA9").json(), False)
checa("outra conta NÃO vê a fila", "aguardando" in C.get("/stats?event=FESTA9", headers=h(outra)).json(), False)
checa("convidado ainda lê o /stats", C.get("/stats?event=FESTA9").status_code, 200)

print("\n[10] Encerrar conta — leva os dados junto, e ninguém encerra a conta de outro")
alvo = C.post("/signup", data={"email": "sai@t.com", "senha": "senha123"}).json()["token"]
C.post("/event", data={"code": "DELE1"}, headers=h(alvo))
C.post("/ingest", data={"event": "DELE1"}, files={"file": ("f.jpg", jpeg(), "image/jpeg")}, headers=h(alvo))
checa("senha errada não encerra", C.post("/conta/excluir", data={"senha": "chutei"}, headers=h(alvo)).status_code, 403)
checa("anônimo não encerra", C.post("/conta/excluir", data={"senha": "senha123"}).status_code, 401)
checa("fotógrafa comum não usa a rota de admin",
      C.post("/admin/conta/excluir", data={"email": "sai@t.com"}, headers=h(dona)).status_code, 403)
checa("o titular encerra", C.post("/conta/excluir", data={"senha": "senha123"}, headers=h(alvo)).status_code, 200)
checa("a conta sumiu", rig.store.conta("sai@t.com"), None)
checa("as fotos dela sumiram", C.get("/photos?event=DELE1").status_code, 404)
checa("a sessão morreu junto", C.get("/me", headers=h(alvo)).status_code, 401)
checa("admin não apaga a si mesmo",
      C.post("/admin/conta/excluir", data={"email": "chefe@t.com"}, headers=h(chefe)).status_code, 400)

print("\n[11] Compartilhar (Web Share Target) — o caminho da foto pelo menu do Android")
import json as _json
_WEB = os.path.join(RAIZ, "app", "web")
_mani = _json.load(open(os.path.join(_WEB, "manifest.webmanifest"), encoding="utf-8"))
_st = _mani.get("share_target", {})
checa("o manifest declara share_target", bool(_st), True)
checa("o Android manda por POST", _st.get("method"), "POST")
checa("multipart (é o único enctype que carrega arquivo)", _st.get("enctype"), "multipart/form-data")
_arq = (_st.get("params") or {}).get("files") or [{}]
checa("o campo dos arquivos se chama 'fotos' (o sw.js lê esse nome)", _arq[0].get("name"), "fotos")
checa("aceita imagem", "image/*" in (_arq[0].get("accept") or []), True)
# a action tem que cair dentro do scope, senão o Chrome ignora o share_target inteiro
_acao = _st.get("action", "")
checa("a action fica dentro do scope", _acao.lstrip("./").startswith("compartilhar"), True)

_sw = open(os.path.join(_WEB, "sw.js"), encoding="utf-8").read()
checa("o service worker atende o POST do compartilhamento", "'POST'" in _sw and "compartilhar" in _sw, True)
checa("responde com 303 (POST vira GET na página)", "303" in _sw, True)
checa("o cache do lote NÃO é apagado no activate", "k !== CACHE_SHARE" in _sw, True)
_idx = open(os.path.join(_WEB, "index.html"), encoding="utf-8").read()
checa("a página lê o lote e o consome", "receberDoCompartilhamento" in _idx, True)
checa("o caminho antigo continua existindo", "onchange=\"uploadPhoto(event)\"" in _idx, True)

# degrade sem service worker: o POST cai no servidor e não pode virar 405 na cara dela
_antes = len(C.get("/photos?event=FESTA9").json()["photos"])
r = C.post("/compartilhar", files={"fotos": ("f.jpg", jpeg(), "image/jpeg")}, data={"event": "FESTA9"})
checa("sem service worker, o POST responde página (não 405)", r.status_code, 200)
checa("é HTML legível", r.headers["content-type"].startswith("text/html"), True)
checa("explica o que fazer", "Enviar foto da câmera" in r.text, True)
checa("reinstala o service worker", "serviceWorker" in r.text, True)
checa("abrir /compartilhar no navegador não quebra", C.get("/compartilhar").status_code, 200)
# a rota é anônima de propósito (o Android não manda token) — então ela NÃO pode publicar foto
checa("a rota NÃO virou upload anônimo: nada entrou no evento",
      len(C.get("/photos?event=FESTA9").json()["photos"]), _antes)

print("")
print("[12] Trocar o proprio login e a propria senha - sem depender do admin")
tk = C.post("/signup", data={"email": "muda@t.com", "senha": "senha123", "nome": "Muda"}).json()["token"]
C.post("/event", data={"code": "MUD1", "name": "Festa da Muda"}, headers=h(tk))
C.post("/ingest", data={"event": "MUD1"}, files={"file": ("f.jpg", jpeg(), "image/jpeg")}, headers=h(tk))

checa("anonimo nao troca credencial", C.post("/conta/credenciais", data={"atual": "senha123"}).status_code, 401)
checa("senha atual errada nao passa",
      C.post("/conta/credenciais", data={"atual": "chutei", "nova_senha": "novasenha"}, headers=h(tk)).status_code, 403)
checa("senha nova curta demais",
      C.post("/conta/credenciais", data={"atual": "senha123", "nova_senha": "123"}, headers=h(tk)).status_code, 400)
checa("login com espaco nao passa",
      C.post("/conta/credenciais", data={"atual": "senha123", "novo_login": "no me"}, headers=h(tk)).status_code, 400)
checa("login curto demais nao passa",
      C.post("/conta/credenciais", data={"atual": "senha123", "novo_login": "ab"}, headers=h(tk)).status_code, 400)
checa("login ja usado por outra conta",
      C.post("/conta/credenciais", data={"atual": "senha123", "novo_login": "dona@t.com"}, headers=h(tk)).status_code, 409)
checa("NAO da para virar admin renomeando a conta",
      C.post("/conta/credenciais", data={"atual": "senha123", "novo_login": "reservado@t.com"}, headers=h(tk)).status_code, 403)
checa("e continua sem ser admin", C.get("/admin/saude", headers=h(tk)).status_code, 403)

r = C.post("/conta/credenciais", data={"atual": "senha123", "novo_login": "MudaNova", "nova_senha": "outrasenha"}, headers=h(tk))
checa("troca login + senha de uma vez", r.status_code, 200)
j = r.json()
checa("login virou minusculo", j["email"], "mudanova")
checa("avisa que a senha do FTP mudou junto", j["ftp_mudou"], True)
checa("o login velho nao entra mais", C.post("/login", data={"email": "muda@t.com", "senha": "outrasenha"}).status_code, 401)
checa("a senha velha nao entra mais", C.post("/login", data={"email": "mudanova", "senha": "senha123"}).status_code, 401)
checa("o login NOVO entra", C.post("/login", data={"email": "mudanova", "senha": "outrasenha"}).status_code, 200)
checa("a sessao antiga caiu", C.get("/me", headers=h(tk)).status_code, 401)
novo = j["token"]
checa("o token devolvido ja vale", C.get("/me", headers=h(novo)).status_code, 200)
evs = C.get("/events", headers=h(novo)).json()["events"]
checa("o evento veio junto com o login novo", [e["code"] for e in evs], ["MUD1"])
checa("a foto continua no evento", len(C.get("/photos?event=MUD1").json()["photos"]), 1)
checa("e ela ainda manda no evento", C.post("/event/close", data={"code": "MUD1"}, headers=h(novo)).status_code, 200)
checa("a conta velha sumiu de vez", rig.store.conta("muda@t.com"), None)
# a marca d'agua em PNG e coluna de photographer: nao pode sumir na renomeacao
_png = io.BytesIO(); Image.new("RGBA", (40, 40), (255, 0, 0, 255)).save(_png, "PNG")
tk2 = C.post("/signup", data={"email": "comlogo@t.com", "senha": "senha123"}).json()["token"]
C.post("/conta/logo", files={"file": ("l.png", _png.getvalue(), "image/png")}, headers=h(tk2))
checa("tem logo antes de renomear", C.get("/me", headers=h(tk2)).json()["tem_logo"], True)
r3 = C.post("/conta/credenciais", data={"atual": "senha123", "novo_login": "semarroba"}, headers=h(tk2))
checa("renomeou", r3.status_code, 200)
checa("o logo sobreviveu a renomeacao", C.get("/me", headers=h(r3.json()["token"])).json()["tem_logo"], True)
checa("e o PNG ainda e servido", C.get("/conta/logo", headers=h(r3.json()["token"])).status_code, 200)

r2 = C.post("/conta/credenciais", data={"atual": "outrasenha", "nova_senha": "terceira1"}, headers=h(novo))
checa("troca so a senha", r2.status_code, 200)
checa("e o login fica igual", r2.json()["email"], "mudanova")
checa("nao avisa FTP a toa", r2.json()["ftp_mudou"], False)
checa("entra com a senha nova", C.post("/login", data={"email": "mudanova", "senha": "terceira1"}).status_code, 200)

print("")
print("[13] Instalar o app: e o que destrava o menu Compartilhar - nao pode ficar atras do login")
_idx2 = open(os.path.join(RAIZ, "app", "web", "index.html"), encoding="utf-8").read()
checa("tem tela propria de instalar", _idx2.count('id="s-instalar"'), 1)
checa("o link aparece NA TELA DE LOGIN", "abrirInstalar('login')" in _idx2, True)
checa("e continua no painel", "abrirInstalar('dash')" in _idx2, True)
checa("explica que e isso que liga o Compartilhar", 'aparece no menu' in _idx2, True)
checa("ensina o caminho manual quando o navegador nao oferece", "Adicionar a Tela de Inicio" in _idx2 or "Adicionar à Tela de Início" in _idx2, True)
# regressao de CSS: `.tips b` pegava tambem o <b> aninhado e jogava frase inteira em caixa alta
checa("o titulo de .tips so pega o filho direto", ".tips > b{" in _idx2, True)
checa("e a versao que quebrava o texto sumiu", (chr(10) + ".tips b{") in _idx2, False)

print("")
print("[14] Botao Voltar do celular: nao pode SAIR DO APP de qualquer tela")
_i = _idx2
checa("existe mapa de para-onde-voltar", "VOLTAR_PARA" in _i, True)
checa("o popstate e tratado", "addEventListener('popstate'" in _i, True)
checa("a sentinela do historico e armada no boot", "armarVoltar();" in _i, True)
checa("tela raiz avisa antes de sair", "voltar de novo para sair" in _i, True)
# um Voltar sem querer NAO pode encerrar o evento dela
checa("voltar do evento nao chama stopEvent", "'event':       ()=>{ clearInterval(state.liveTimer); go('dash'); }" in _i, True)
# a acao mais repetida da festa tem que vir ANTES do QR no HTML (acima da dobra)
checa("enviar fotos vem antes do QR", _i.find('id="ev-shoot"') < _i.find('class="ticket"'), True)
checa("o seletor de arquivo veio junto", _i.find('id="live-upload"') < _i.find('class="ticket"'), True)
checa("rotulo nao exclui quem usa o celular", "da câmera':'Simular" in _i, False)
# A invariante e o SENTIDO, nao a frase: a porta de quem fotografa precisa dizer que da
# para trabalhar so com o celular (a Patricia as vezes usa aparelho emprestado). A frase
# exata mudou no plano 3 (ADR-0040) e o teste cobrava a antiga, ao pe da letra.
_porta_foto = _i[_i.find('entrarComoFotografo()'):][:400]
checa("a landing fala com quem usa o celular", "celular" in _porta_foto, True)

print("")
print("[15] Painel do admin: numeros por conta e contatos — e o portao continua fechado")
r = C.get("/admin/resumo", headers=h(chefe))
checa("admin ve o resumo", r.status_code, 200)
_j = r.json()
checa("tem leitura de credito", sorted(_j["credito"].keys()),
      ["creditos_dados", "creditos_livres", "eventos_criados", "eventos_orfaos", "eventos_vazios"])
_umа = _j["fotografos_lista"][0]
checa("cada conta traz os numeros que decidem credito",
      all(k in _umа for k in ("fotos", "convidados", "contatos", "bytes", "ao_vivo", "ultima_foto")), True)
# a lista tem que mostrar ate conta que nunca criou evento (subconsulta, nao JOIN)
C.post("/signup", data={"email": "vazia@t.com", "senha": "senha123"})
checa("conta sem evento nenhum aparece na lista",
      any(f["email"] == "vazia@t.com" for f in C.get("/admin/resumo", headers=h(chefe)).json()["fotografos_lista"]), True)

# contatos sao nome + telefone de convidado: SO admin
checa("admin le os contatos", C.get("/admin/contatos", headers=h(chefe)).status_code, 200)
checa("fotografa comum NAO le os contatos de todos", C.get("/admin/contatos", headers=h(dona)).status_code, 403)
checa("anonimo NAO le", C.get("/admin/contatos").status_code, 403)
# o evento que tinha contato foi apagado la em [6]; cria um agora para ter o que ler
C.post("/event", data={"code": "CONT1", "name": "Festa com contato"}, headers=h(dona))
C.post("/selfie", data={"event": "CONT1", "consent": "true", "nome": "Bia", "contato": "13 98888-0000"},
       files={"file": ("s.jpg", jpeg(), "image/jpeg")})
_cs = C.get("/admin/contatos", headers=h(chefe)).json()["contatos"]
checa("traz o contato com o evento e o dono",
      all(k in (_cs[0] if _cs else {}) for k in ("nome", "contato", "evento", "dono", "ts")), True)


print("")
print("[16] Cadastro NAO pode reivindicar um login de admin")
checa("signup com login de admin JA existente", C.post("/signup", data={"email": "chefe@t.com", "senha": "outra123"}).status_code, 403)
checa("signup com login de admin SEM conta", C.post("/signup", data={"email": "reservado@t.com", "senha": "outra123"}).status_code, 403)
checa("e a conta reservada continua sem existir", rig.store.conta("reservado@t.com"), None)
checa("cadastro normal continua funcionando", C.post("/signup", data={"email": "gente@t.com", "senha": "senha123"}).status_code, 200)
checa("conta nova nasce com 100 creditos", C.post("/login", data={"email": "gente@t.com", "senha": "senha123"}).json()["credits"], 100)

print("")
print("[17] Retencao de biometria por conta (album permanente)")
checa("so admin muda retencao", C.post("/admin/retencao", data={"email": "dona@t.com", "dias": "0"}, headers=h(dona)).status_code, 403)
checa("anonimo nao muda", C.post("/admin/retencao", data={"email": "dona@t.com", "dias": "0"}).status_code, 403)
checa("conta inexistente", C.post("/admin/retencao", data={"email": "nao@existe", "dias": "0"}, headers=h(chefe)).status_code, 404)
checa("admin desliga a expiracao", C.post("/admin/retencao", data={"email": "dona@t.com", "dias": "0"}, headers=h(chefe)).json()["ret_bio_dias"], 0)
import numpy as _np
C.post("/event", data={"code": "PERM1"}, headers=h(dona))
C.post("/event", data={"code": "TEMP1"}, headers=h(outra))
rig.store.salva_convidado("gperm", "PERM1", _np.zeros(512, _np.float32))
rig.store.salva_convidado("gtemp", "TEMP1", _np.zeros(512, _np.float32))
rig.store.q("UPDATE guest SET criado=? WHERE id IN (?,?)", (time.time() - 40 * 86400, "gperm", "gtemp"))
rig.store.expirar(7, 90)
_vivos = [r["id"] for r in rig.store.q("SELECT id FROM guest", (), "all")]
checa("biometria da conta isenta SOBREVIVEU", "gperm" in _vivos, True)
checa("biometria da conta normal expirou", "gtemp" in _vivos, False)
checa("admin volta ao padrao", C.post("/admin/retencao", data={"email": "dona@t.com", "dias": ""}, headers=h(chefe)).json()["ret_bio_dias"], None)


print("")
print("[18] Zerar dados e compactar — sem levar as contas junto")
checa("so admin zera", C.post("/admin/zerar", data={"confirmacao": "ZERAR"}, headers=h(dona)).status_code, 403)
checa("anonimo nao zera", C.post("/admin/zerar", data={"confirmacao": "ZERAR"}).status_code, 403)
checa("sem a palavra certa nao zera", C.post("/admin/zerar", data={"confirmacao": "sim"}, headers=h(chefe)).status_code, 400)
# guarda o que NAO pode sumir
_antes = {f["email"]: (f["credits"], f["credits_total"]) for f in C.get("/admin/resumo", headers=h(chefe)).json()["fotografos_lista"]}
_png = io.BytesIO(); Image.new("RGBA", (30, 30), (0, 255, 0, 255)).save(_png, "PNG")
C.post("/conta/logo", files={"file": ("l.png", _png.getvalue(), "image/png")}, headers=h(dona))
C.post("/admin/retencao", data={"email": "dona@t.com", "dias": "0"}, headers=h(chefe))
_r = C.post("/admin/zerar", data={"confirmacao": "zerar"}, headers=h(chefe))
checa("admin zera (aceita minusculo)", _r.status_code, 200)
_z = C.get("/admin/resumo", headers=h(chefe)).json()
checa("nao sobrou foto", _z["fotos"], 0)
checa("nao sobrou convidado", _z["convidados"], 0)
checa("nao sobrou contato", _z["contatos"], 0)
checa("nao sobrou evento", _z["eventos"], 0)
# o que TEM que sobreviver
_dep = {f["email"]: (f["credits"], f["credits_total"]) for f in _z["fotografos_lista"]}
checa("todas as contas continuam existindo", sorted(_dep), sorted(_antes))
checa("creditos intactos", _dep, _antes)
checa("a senha continua valendo", C.post("/login", data={"email": "dona@t.com", "senha": "senha123"}).status_code, 200)
checa("a marca d'agua PNG sobreviveu", C.get("/me", headers=h(dona)).json()["tem_logo"], True)
checa("a retencao por conta sobreviveu",
      [f["ret_bio_dias"] for f in _z["fotografos_lista"] if f["email"] == "dona@t.com"], [0])
# e o app continua servindo depois de zerar
C.post("/event", data={"code": "DEPOIS1"}, headers=h(dona))
_n = C.post("/ingest", data={"event": "DEPOIS1"}, files={"file": ("f.jpg", jpeg(), "image/jpeg")}, headers=h(dona))
checa("da para usar normalmente depois de zerar", _n.status_code, 200)
checa("compactar e so do admin", C.post("/admin/compactar", headers=h(dona)).status_code, 403)
checa("admin compacta", C.post("/admin/compactar", headers=h(chefe)).status_code, 200)


print("")
print("[19] Leitura NAO cria evento (fabrica de orfaos fechada)")
_orf_antes = len(C.get("/admin/orfaos", headers=h(chefe)).json()["orfaos"])
checa("/stats com codigo inexistente -> 404", C.get("/stats?event=NAOEXISTE").status_code, 404)
checa("/photos com codigo inexistente -> 404", C.get("/photos?event=NAOEXISTE").status_code, 404)
checa("/feed com codigo inexistente -> 404", C.get("/feed?event=NAOEXISTE&guest_id=x").status_code, 404)
checa("e NAO nasceu evento nenhum", rig.store.evento("NAOEXISTE"), None)
checa("nenhum orfao novo", len(C.get("/admin/orfaos", headers=h(chefe)).json()["orfaos"]), _orf_antes)
# o caminho de verdade continua inteiro
C.post("/event", data={"code": "LEIT1"}, headers=h(dona))
checa("/stats de evento que existe", C.get("/stats?event=LEIT1").status_code, 200)
checa("/photos de evento que existe", C.get("/photos?event=LEIT1").status_code, 200)
C.post("/ingest", data={"event": "LEIT1"}, files={"file": ("f.jpg", jpeg(), "image/jpeg")}, headers=h(dona))
_s = C.post("/selfie", data={"event": "LEIT1", "consent": "true"}, files={"file": ("s.jpg", jpeg(), "image/jpeg")})
checa("convidado ainda se registra", _s.status_code, 200)
checa("e recebe a foto dele", len(_s.json()["matches"]), 1)
# a cadeia real que ressuscitou um evento apagado em producao:
# celular antigo pede /feed -> servidor recria como orfao -> app da fotografa adota de volta
_gid = _s.json()["guest_id"]
C.post("/event/delete", data={"code": "LEIT1"}, headers=h(dona))
checa("celular antigo pedindo /feed nao ressuscita o evento", C.get("/feed?event=LEIT1&guest_id=" + _gid).status_code, 404)
checa("e o evento continua apagado", rig.store.evento("LEIT1"), None)
C.post("/event/adotar", data={"codes": "LEIT1"}, headers=h(dona))
checa("adotar tambem nao faz nascer evento", rig.store.evento("LEIT1"), None)


print("")
print("[20] Tela do convidado e botoes de envio da fotografa")
_h = open(os.path.join(RAIZ, "app", "web", "index.html"), encoding="utf-8").read()
# a tela mandava escanear o QR e nao dava como escanear
checa("existe botao de escanear", _h.count(chr(39) + "btn-scan" + chr(39)) >= 1 or "id=\"btn-scan\"" in _h, True)
checa("existe o leitor sobreposto", "id=\"scanner\"" in _h, True)
checa("usa BarcodeDetector do navegador (sem lib nova)", "BarcodeDetector" in _h, True)
checa("degrada quando o aparelho nao le QR", "mostrarBotaoScan" in _h, True)
# camera do celular visivel, separada da galeria
checa("botao de abrir a camera", "Abrir câmera" in _h, True)
checa("e o de mandar da galeria", "Enviar foto do celular" in _h, True)
checa("abre a camera NATIVA (capture)", "capture=\"environment\"" in _h, True)
checa("botao separado para a galeria", "id=\"ev-galeria\"" in _h, True)
checa("mostra as formas sem tocar no app", "id=\"ev-semtoque\"" in _h, True)
# o Voltar nao pode sair do app com uma foto aberta na tela
checa("sobreposicao consome o Voltar", "fecharSobreposicao" in _h, True)
checa("o popstate checa a sobreposicao ANTES da tela",
      _h.index("if(fecharSobreposicao())") < _h.index("const t=telaAtiva(), f=VOLTAR_PARA[t];"), True)


print("")
print("[21] Credito DESLIGADO — nesta fase criar evento e de graca")
# Ate 2026-08-30 sair 1 credito por evento novo era o comportamento certo, e este
# teste guardava a regra "8 tentativas do mesmo evento = 1 credito" (bug real: o app
# repete o POST quando a rede esta ruim e o evento queimava 8). O dono cortou o
# credito: tudo gratis, com login. O teste agora guarda o OPOSTO — que nada e gasto —
# porque um contador que volta a descontar em silencio bloquearia a fotografa no meio
# de uma festa. As colunas continuam na base de proposito (historico + painel do admin).
_tk = C.post("/signup", data={"email": "cred@t.com", "senha": "senha123"}).json()["token"]
_c0 = C.get("/me", headers=h(_tk)).json()["credits"]
for _ in range(8): C.post("/event", data={"code": "REPET"}, headers=h(_tk))
C.post("/event", data={"code": "OUTRO1"}, headers=h(_tk))
checa("criar 2 eventos NAO gasta credito", _c0 - C.get("/me", headers=h(_tk)).json()["credits"], 0)
checa("e a criacao continua funcionando",
      C.post("/event", data={"code": "TERCE"}, headers=h(_tk)).status_code, 200)
checa("entrar na conta NAO gasta credito",
      C.post("/login", data={"email": "cred@t.com", "senha": "senha123"}).json()["credits"],
      C.get("/me", headers=h(_tk)).json()["credits"])
checa("o login diz se a conta e admin (o botao do painel depende disso)",
      C.post("/login", data={"email": "cred@t.com", "senha": "senha123"}).json().get("admin"), False)

print("")
print("[22] Conta de EMPRESA: ve e baixa tudo, mas nao cria nem apaga sem senha de admin")
_et = C.post("/signup", data={"email": "salao@t.com", "senha": "senha123"}).json()["token"]
checa("so admin marca conta como empresa", C.post("/admin/empresa", data={"email": "salao@t.com"}, headers=h(dona)).status_code, 403)
checa("admin marca", C.post("/admin/empresa", data={"email": "salao@t.com", "ligado": "1"}, headers=h(chefe)).json()["empresa"], True)
checa("o app fica sabendo pelo /me", C.get("/me", headers=h(_et)).json()["empresa"], True)
checa("e sabe que NAO e admin", C.get("/me", headers=h(_et)).json()["admin"], False)
# a trava vive no SERVIDOR: esconder o botao na tela nao segura ninguem
checa("criar album SEM senha de admin", C.post("/event", data={"code": "ALB1"}, headers=h(_et)).status_code, 403)
checa("criar com senha ERRADA", C.post("/event", data={"code": "ALB1", "senha_admin": "chutei"}, headers=h(_et)).status_code, 403)
checa("criar com a senha do admin", C.post("/event", data={"code": "ALB1", "senha_admin": "senha123"}, headers=h(_et)).status_code, 200)
checa("apagar album SEM senha", C.post("/event/delete", data={"code": "ALB1"}, headers=h(_et)).status_code, 403)
checa("apagar foto SEM senha", C.post("/photo/delete", data={"event": "ALB1", "photo_id": "x"}, headers=h(_et)).status_code, 403)
# o que a EQUIPE pode: ver, e receber foto normalmente
checa("equipe ve os albuns", C.get("/events", headers=h(_et)).status_code, 200)
checa("equipe manda foto para o album", C.post("/ingest", data={"event": "ALB1"},
      files={"file": ("f.jpg", jpeg(), "image/jpeg")}, headers=h(_et)).status_code, 200)
checa("apagar com a senha do admin funciona", C.post("/event/delete", data={"code": "ALB1", "senha_admin": "senha123"}, headers=h(_et)).status_code, 200)
# conta comum nao e afetada por nada disso
checa("conta comum cria sem senha nenhuma", C.post("/event", data={"code": "NORM1"}, headers=h(dona)).status_code, 200)
checa("conta comum apaga sem senha nenhuma", C.post("/event/delete", data={"code": "NORM1"}, headers=h(dona)).status_code, 200)


print("")
print("[23] Miniatura como COLUNA (ADR-0022)")
_mt = C.post("/signup", data={"email": "mini@t.com", "senha": "senha123"}).json()["token"]
C.post("/event", data={"code": "MINI1"}, headers=h(_mt))
_pid = C.post("/ingest", data={"event": "MINI1"}, files={"file": ("f.jpg", jpeg(), "image/jpeg")},
                headers=h(_mt)).json()["photo_id"]
_cheia = C.get("/img/MINI1/" + _pid + ".jpg")
_mini  = C.get("/img/MINI1/" + _pid + ".jpg?t=1")
checa("a foto inteira continua servida", _cheia.status_code, 200)
checa("a miniatura tem rota propria", _mini.status_code, 200)
checa("miniatura e MENOR que a foto", len(_mini.content) < len(_cheia.content), True)
checa("as duas sao imagem", _mini.headers["content-type"], "image/jpeg")
# foto ANTERIOR a coluna existir: gera uma vez e guarda, sem migracao que trave a VM
rig.store.q("UPDATE photo SET thumb=NULL WHERE id=?", (_pid,))
checa("foto antiga nasce sem miniatura", rig.store.thumb_bytes("MINI1", _pid), None)
checa("pedir a miniatura funciona mesmo assim", C.get("/img/MINI1/" + _pid + ".jpg?t=1").status_code, 200)
checa("e ela fica guardada para a proxima", rig.store.thumb_bytes("MINI1", _pid) is not None, True)
checa("foto que nao existe continua 404", C.get("/img/MINI1/naoexiste.jpg?t=1").status_code, 404)
# a grade do app tem que pedir a miniatura, nao a foto inteira
_h2 = open(os.path.join(RAIZ, "app", "web", "index.html"), encoding="utf-8").read()
checa("a grade usa mini()", _h2.count(chr(36) + "{mini(p.src)}"), 2)

print("[24] DIREITO DE EXCLUSAO da convidada (LGPD Art. 18) — nao tinha teste nenhum")
# Esta rota e a condicao no.3 da decisao registrada em docs/PRODUTO.md §3b-2: e ela que
# sustenta o argumento "quem registrou foi o dono do evento; reclame com ele". Se quebrar
# num refactor, o alicerce juridico daquela decisao cai junto, em silencio. Por isso existe
# este teste — a rota mais importante para conformidade era a menos protegida do sistema.
_ld = "lgpd@t.com"
rig.store.cria_conta(_ld, "senha123", "Dona LGPD")
_lt = C.post("/login", data={"email": _ld, "senha": "senha123"}).json()["token"]
C.post("/ingest", data={"event": "LGPD1"}, files={"file": ("f.jpg", jpeg(), "image/jpeg")}, headers=h(_lt))
_s = C.post("/selfie", data={"event": "LGPD1", "consent": "true", "nome": "Bia", "contato": "11988"},
            files={"file": ("s.jpg", jpeg(), "image/jpeg")})
_gid = _s.json()["guest_id"]
checa("a convidada existe antes de sair", rig.store.convidado_existe("LGPD1", _gid), True)
checa("e ela aparece nos contatos da dona",
      len(C.get("/contatos?event=LGPD1", headers=h(_lt)).json()["contatos"]), 1)
# a saida NAO pode exigir login: a convidada nao tem conta nenhuma
_x = C.post("/convidado/excluir", data={"event": "LGPD1", "guest_id": _gid})
checa("sair NAO exige login (a convidada nao tem conta)", _x.status_code, 200)
checa("o servidor confirma que removeu", _x.json().get("removido"), True)
checa("a BIOMETRIA dela sumiu de verdade", rig.store.convidado_existe("LGPD1", _gid), False)
checa("o feed dela morre junto", C.get(f"/feed?event=LGPD1&guest_id={_gid}").json().get("photos", []), [])
# apagar de novo nao pode explodir — a convidada pode tocar duas vezes no botao
checa("apagar duas vezes nao quebra",
      C.post("/convidado/excluir", data={"event": "LGPD1", "guest_id": _gid}).status_code, 200)
# guest_id de outro evento nao pode apagar dado deste
checa("id inexistente nao acha nada",
      C.post("/convidado/excluir", data={"event": "LGPD1", "guest_id": "naoexiste"}).json().get("removido"), False)
# a EXPIRACAO automatica precisa continuar funcionando (a outra metade da retencao)
checa("expirar roda e devolve contagem", set(rig.store.expirar(7, 90).keys()) >= {"convidados", "fotos"}, True)
# o botao de saida tem que estar VISIVEL na galeria dela, nao escondido numa tela de ajuda
_h3 = open(os.path.join(RAIZ, "app", "web", "index.html"), encoding="utf-8").read()
checa("o app chama a rota de exclusao", "/convidado/excluir" in _h3, True)

print("")
print("[25] PERFIL de conta (ADR-0030): o servidor declara, o cliente obedece")
# O perfil e APRESENTACAO (vocabulario, blocos visiveis, tokens de cor) — nunca poder.
# Poder continua nos testes [22] (empresa/_exige_elevacao) e de admin. Aqui se guarda o
# contrato: conta comum e 'pro'; virou empresa, o perfil acompanha nos TRES lugares em
# que o app pode ficar sabendo (/signup, /login e /me — regra da ADR-0025).
_pj = C.post("/signup", data={"email": "perfil@t.com", "senha": "senha123"}).json()
checa("conta nova nasce 'pro' ja no /signup", _pj.get("perfil"), "pro")
checa("e o /signup tambem diz que nao e empresa", _pj.get("empresa"), False)
_pl = C.post("/login", data={"email": "perfil@t.com", "senha": "senha123"}).json()
checa("o /login informa o perfil", _pl.get("perfil"), "pro")
checa("o /me informa o perfil", C.get("/me", headers=h(_pl["token"])).json().get("perfil"), "pro")
C.post("/admin/empresa", data={"email": "perfil@t.com", "ligado": "1"}, headers=h(chefe))
checa("marcada como empresa, o perfil acompanha no /me",
      C.get("/me", headers=h(_pl["token"])).json().get("perfil"), "empresa")
checa("e no /login tambem",
      C.post("/login", data={"email": "perfil@t.com", "senha": "senha123"}).json().get("perfil"), "empresa")
C.post("/admin/empresa", data={"email": "perfil@t.com", "ligado": "0"}, headers=h(chefe))
checa("desligada, volta a 'pro'",
      C.get("/me", headers=h(_pl["token"])).json().get("perfil"), "pro")

print("\n[26] Confiabilidade: idempotencia de ingestao, health do pipeline e latencia")
# Cenario real: a camera reenvia por retentativa, ou o celular com internet ruim manda o
# lote de novo. Antes, a MESMA foto virava duas linhas, dois processamentos e duas copias
# na galeria do convidado. O convidado via a mesma foto duplicada.
C.post("/event", data={"code": "IDEM1", "brand": "DONA"}, headers=h(dona))
_foto = jpeg()
_r1 = C.post("/ingest", data={"event": "IDEM1"}, files={"file": ("a.jpg", _foto, "image/jpeg")}, headers=h(dona)).json()
_r2 = C.post("/ingest", data={"event": "IDEM1"}, files={"file": ("a.jpg", _foto, "image/jpeg")}, headers=h(dona)).json()
checa("foto reenviada devolve a MESMA entrega", _r2["photo_id"], _r1["photo_id"])
checa("e se declara duplicada", _r2.get("duplicada"), True)
checa("a primeira NAO e duplicada", _r1.get("duplicada"), False)
checa("o evento continua com UMA foto", len(C.get("/photos?event=IDEM1").json()["photos"]), 1)
# foto DIFERENTE no mesmo evento continua entrando (o dedupe nao pode comer foto nova)
b = io.BytesIO(); Image.new("RGB", (200, 200), (10, 200, 30)).save(b, "JPEG")
_r3 = C.post("/ingest", data={"event": "IDEM1"}, files={"file": ("b.jpg", b.getvalue(), "image/jpeg")}, headers=h(dona)).json()
checa("foto diferente entra normalmente", _r3.get("duplicada"), False)
checa("agora o evento tem duas fotos", len(C.get("/photos?event=IDEM1").json()["photos"]), 2)
# a MESMA foto em OUTRO evento e outra entrega (marca/dono diferentes), nao duplicata
C.post("/event", data={"code": "IDEM2", "brand": "DONA"}, headers=h(dona))
_r4 = C.post("/ingest", data={"event": "IDEM2"}, files={"file": ("a.jpg", _foto, "image/jpeg")}, headers=h(dona)).json()
checa("mesma foto em OUTRO evento nao e duplicata", _r4.get("duplicada"), False)
checa("e o outro evento tem a sua propria copia", len(C.get("/photos?event=IDEM2").json()["photos"]), 1)
# a duplicata devolve os mesmos convidados da entrega original (cliente nao ve diferenca)
_sf = C.post("/selfie", data={"event": "IDEM1", "consent": "true"},
             files={"file": ("s.jpg", jpeg(), "image/jpeg")}).json()
_r5 = C.post("/ingest", data={"event": "IDEM1"}, files={"file": ("a.jpg", _foto, "image/jpeg")}, headers=h(dona)).json()
checa("duplicata devolve os convidados ja entregues", _sf["guest_id"] in _r5["matched_guests"], True)

# A PERGUNTA QUE DECIDE O DEDUPE: o convidado que chega DEPOIS ainda casa com a foto?
# Se pular o reprocessamento deixasse o convidado atrasado sem a foto, a idempotencia
# seria uma troca ruim (economiza CPU, perde entrega). Nao deixa: a duplicata nao cria
# foto nova, mas os ROSTOS da original continuam no indice, e a selfie faz backfill
# contra rostos_de(evento). Travado aqui para ninguem "otimizar" isso por engano.
C.post("/event", data={"code": "TARDE1", "brand": "DONA"}, headers=h(dona))
C.post("/ingest", data={"event": "TARDE1"}, files={"file": ("a.jpg", _foto, "image/jpeg")}, headers=h(dona))
_dup = C.post("/ingest", data={"event": "TARDE1"}, files={"file": ("a.jpg", _foto, "image/jpeg")}, headers=h(dona)).json()
checa("(cenario) a 2a foi mesmo tratada como duplicata", _dup.get("duplicada"), True)
_tardio = C.post("/selfie", data={"event": "TARDE1", "consent": "true"},
                 files={"file": ("s.jpg", jpeg(), "image/jpeg")}).json()
checa("convidado que chega DEPOIS casa com a foto deduplicada", len(_tardio["matches"]), 1)
_feed = C.get(f"/feed?event=TARDE1&guest_id={_tardio['guest_id']}").json()
checa("e a foto chega no feed dele", len(_feed["photos"]), 1)

# o caminho da CAMERA (FTP) usa ingerir_bytes, nao /ingest: dedupe vale la tambem
C.post("/event", data={"code": "FTP1", "brand": "DONA"}, headers=h(dona))
_p1, _n1 = rig.ingerir_bytes("FTP1", _foto)
_p2, _n2 = rig.ingerir_bytes("FTP1", _foto)     # retentativa da camera
checa("retentativa do FTP devolve a mesma foto", _p2, _p1)
checa("e nao duplica no evento", len(C.get("/photos?event=FTP1").json()["photos"]), 1)
checa("e devolve o mesmo n_faces", _n2, _n1)

# health deixou de ser tres constantes: bate no banco de verdade
_hj = C.get("/health").json()
checa("health confere o banco", _hj.get("db_ok"), True)
checa("health responde ok", _hj.get("ok"), True)
checa("health nao vaza numero de negocio", any(k in _hj for k in ("photos", "fotos", "contatos", "clientes")), False)

# latencia: numero do SLA atras de admin
checa("latencias: anonimo nao ve", C.get("/admin/latencias").status_code, 403)
checa("latencias nega fotografa comum", C.get("/admin/latencias", headers=h(dona)).status_code, 403)
_lj = C.get("/admin/latencias", headers=h(chefe)).json()
checa("admin ve amostras de latencia", _lj["amostras"] >= 1, True)
checa("e o alvo declarado do SLA", _lj["alvo_ms"], 10000)
# a duplicata nao processa: se entrasse na janela, entraria como ~0ms e maquiaria o P95
_antes = C.get("/admin/latencias", headers=h(chefe)).json()["amostras"]
C.post("/ingest", data={"event": "IDEM1"}, files={"file": ("a.jpg", _foto, "image/jpeg")}, headers=h(dona))
_depois = C.get("/admin/latencias", headers=h(chefe)).json()["amostras"]
checa("duplicata NAO entra na conta (nao maquia o P95)", _depois, _antes)

print("\n[27] ADMIN promovido pelo painel + contatos mascarados")
# Caso real: dar admin a alguem para ele conhecer o sistema. Antes so dava editando a
# variavel de ambiente da VM e reiniciando.
C.post("/signup", data={"email": "danilo@t.com", "senha": "senha123", "nome": "Danilo"})
_dn = C.post("/login", data={"email": "danilo@t.com", "senha": "senha123"}).json()
checa("conta nova NAO nasce admin", _dn.get("admin"), False)
checa("e nao entra no painel", C.get("/admin/resumo", headers=h(_dn["token"])).status_code, 403)
checa("fotografa comum NAO promove ninguem",
      C.post("/admin/promover", data={"email": "danilo@t.com", "ligado": "1"}, headers=h(dona)).status_code, 403)
checa("anonimo NAO promove", C.post("/admin/promover", data={"email": "danilo@t.com", "ligado": "1"}).status_code, 403)
checa("admin promove", C.post("/admin/promover", data={"email": "danilo@t.com", "ligado": "1"},
                              headers=h(chefe)).status_code, 200)
checa("promovido, ele ENTRA no painel", C.get("/admin/resumo", headers=h(_dn["token"])).status_code, 200)
checa("e o /me ja informa o cracha", C.get("/me", headers=h(_dn["token"])).json().get("admin"), True)
checa("promover conta inexistente da 404",
      C.post("/admin/promover", data={"email": "ninguem@t.com", "ligado": "1"}, headers=h(chefe)).status_code, 404)
# trava anti-lockout: quem e admin pela CONFIGURACAO do servidor nao cai pelo app
checa("admin da configuracao NAO pode ser rebaixado",
      C.post("/admin/promover", data={"email": "chefe@t.com", "ligado": "0"}, headers=h(chefe)).status_code, 400)
checa("e ele continua admin", C.get("/admin/resumo", headers=h(chefe)).status_code, 200)
C.post("/admin/promover", data={"email": "danilo@t.com", "ligado": "0"}, headers=h(chefe))
checa("rebaixado, perde o painel", C.get("/admin/resumo", headers=h(_dn["token"])).status_code, 403)

# contatos: mascarado por padrao (ver o FORMATO do dado nao exige ver a pessoa)
C.post("/event", data={"code": "MASC1", "brand": "DONA"}, headers=h(dona))
C.post("/selfie", data={"event": "MASC1", "consent": "true", "nome": "Ana Carolina Souza",
                        "contato": "13991234567"}, files={"file": ("s.jpg", jpeg(), "image/jpeg")})
_mc = C.get("/admin/contatos", headers=h(chefe)).json()
_a = [x for x in _mc["contatos"] if x["event_code"] == "MASC1"][0]
checa("vem marcado como mascarado", _mc.get("mascarado"), True)
checa("nome vira iniciais", _a["nome"], "Ana C. S.")
checa("telefone esconde tudo menos os 2 ultimos", _a["contato"].endswith("67") and "9123" not in _a["contato"], True)
_rv = C.get("/admin/contatos?revelar=1", headers=h(chefe)).json()
_b = [x for x in _rv["contatos"] if x["event_code"] == "MASC1"][0]
checa("revelar=1 mostra o numero real", _b["contato"], "13991234567")
checa("e se declara NAO mascarado", _rv.get("mascarado"), False)

print("\n[28] PELE da conta atribuivel (destrava 'social' / Fóton Festa)")
_pf = C.post("/signup", data={"email": "pele@t.com", "senha": "senha123"}).json()
_pt = _pf["token"]
# o que NAO pode mudar: conta que ja existe (perfil NULL) continua vendo o que via
checa("conta sem pele definida continua 'pro'", _pf.get("perfil"), "pro")
checa("anonimo nao muda pele", C.post("/admin/perfil", data={"email": "pele@t.com", "perfil": "social"}).status_code, 403)
checa("fotografa comum nao muda pele",
      C.post("/admin/perfil", data={"email": "pele@t.com", "perfil": "social"}, headers=h(dona)).status_code, 403)
checa("pele invalida e recusada",
      C.post("/admin/perfil", data={"email": "pele@t.com", "perfil": "banana"}, headers=h(chefe)).status_code, 400)
checa("conta inexistente da 404",
      C.post("/admin/perfil", data={"email": "ninguem@t.com", "perfil": "social"}, headers=h(chefe)).status_code, 404)
# o que o item destrava: 'social' finalmente sai do servidor
C.post("/admin/perfil", data={"email": "pele@t.com", "perfil": "social"}, headers=h(chefe))
checa("agora o /me devolve 'social'", C.get("/me", headers=h(_pt)).json().get("perfil"), "social")
checa("e o /login tambem",
      C.post("/login", data={"email": "pele@t.com", "senha": "senha123"}).json().get("perfil"), "social")
# PERFIL NAO ABRE PORTA: pele 'empresa' NAO da os poderes de empresa
C.post("/admin/perfil", data={"email": "pele@t.com", "perfil": "empresa"}, headers=h(chefe))
checa("pele 'empresa' aparece no /me", C.get("/me", headers=h(_pt)).json().get("perfil"), "empresa")
checa("mas a conta NAO virou empresa de verdade", C.get("/me", headers=h(_pt)).json().get("empresa"), False)
checa("e criar evento NAO passa a exigir senha de admin",
      C.post("/event", data={"code": "PELE1", "brand": "X"}, headers=h(_pt)).status_code, 200)
# vazio volta ao padrao
C.post("/admin/perfil", data={"email": "pele@t.com", "perfil": ""}, headers=h(chefe))
checa("pele vazia volta a derivar", C.get("/me", headers=h(_pt)).json().get("perfil"), "pro")
# e a derivacao antiga continua valendo por cima do NULL
C.post("/admin/empresa", data={"email": "pele@t.com", "ligado": "1"}, headers=h(chefe))
checa("conta empresa sem pele definida deriva 'empresa'", C.get("/me", headers=h(_pt)).json().get("perfil"), "empresa")
C.post("/admin/perfil", data={"email": "pele@t.com", "perfil": "social"}, headers=h(chefe))
checa("e a pele definida VENCE a derivacao", C.get("/me", headers=h(_pt)).json().get("perfil"), "social")
checa("mesmo assim ela continua sendo empresa de verdade", C.get("/me", headers=h(_pt)).json().get("empresa"), True)

print("\n[29] Admin CRIA conta pelo painel, ja com a pele escolhida")
checa("anonimo nao cria conta",
      C.post("/admin/conta/criar", data={"email": "nova1@t.com", "senha": "senha123"}).status_code, 403)
checa("fotografa comum nao cria conta",
      C.post("/admin/conta/criar", data={"email": "nova1@t.com", "senha": "senha123"}, headers=h(dona)).status_code, 403)
checa("senha curta e recusada",
      C.post("/admin/conta/criar", data={"email": "nova1@t.com", "senha": "123"}, headers=h(chefe)).status_code, 400)
checa("pele invalida e recusada",
      C.post("/admin/conta/criar", data={"email": "nova1@t.com", "senha": "senha123", "perfil": "banana"},
             headers=h(chefe)).status_code, 400)
checa("login reservado de admin nao pode ser criado pelo painel tambem",
      C.post("/admin/conta/criar", data={"email": "reservado@t.com", "senha": "senha123"},
             headers=h(chefe)).status_code, 403)
checa("email ja existente da 409",
      C.post("/admin/conta/criar", data={"email": "dona@t.com", "senha": "senha123"}, headers=h(chefe)).status_code, 409)

_nv = C.post("/admin/conta/criar",
             data={"email": "nova1@t.com", "senha": "senha123", "nome": "Nova", "perfil": "social"},
             headers=h(chefe))
checa("cria com sucesso", _nv.status_code, 200)
checa("nasce com 100 creditos (mesmo padrao do /signup)", _nv.json().get("credits"), 100)
checa("nasce ja com a pele escolhida", _nv.json().get("perfil"), "social")

_nvtok = C.post("/login", data={"email": "nova1@t.com", "senha": "senha123"}).json()["token"]
checa("login confirma a pele", C.get("/me", headers=h(_nvtok)).json().get("perfil"), "social")
# PERFIL NAO ABRE PORTA tambem na criacao: pele 'social' nao te torna admin nem empresa
checa("conta criada nao nasce admin", C.get("/me", headers=h(_nvtok)).json().get("admin"), False)
checa("conta criada nao nasce empresa de verdade", C.get("/me", headers=h(_nvtok)).json().get("empresa"), False)
# pele vazia (padrao) continua derivando pro, igual /signup
_nv2 = C.post("/admin/conta/criar", data={"email": "nova2@t.com", "senha": "senha123"}, headers=h(chefe))
checa("sem pele escolhida, cai no padrao 'pro'", _nv2.json().get("perfil"), "pro")

print("\n[30] LIMIAR de entrega 0,40 e selfie pelo MAIOR rosto (ADR-0034)")
# Pelas rotas de verdade, com um detector que devolve vetores de cosseno CONTROLADO contra
# a selfie. 0,30 e 0,45 estao dos dois lados do limiar novo — o 0,30 era ENTREGUE no 0,25
# antigo, e e exatamente a faixa em que foto de estranho chegava (BENCHMARKS 2026-09-11).
checa("THRESH e 0,40 (baixar exige medir e ADR nova)", rig.THRESH, 0.40)

def _vet(cos):                                  # vetor unitario com <e0, v> = cos
    v = np.zeros(512, np.float32); v[0] = cos; v[1] = (1 - cos * cos) ** 0.5; return v
_E0 = np.zeros(512, np.float32); _E0[0] = 1.0   # "o rosto da convidada"
_E2 = np.zeros(512, np.float32); _E2[2] = 1.0   # outra pessoa, ortogonal a tudo acima

class _Rosto:
    def __init__(self, emb, lado):
        self.normed_embedding = emb; self.bbox = np.array([0, 0, lado, lado], np.float32)
class _Detector:
    def __init__(self, *rostos): self.rostos = list(rostos)
    def get(self, bgr): return self.rostos

def _jpg(cor):                                  # bytes DIFERENTES: a idempotencia nao pode engolir
    b = io.BytesIO(); Image.new("RGB", (200, 200), cor).save(b, "JPEG"); return b.getvalue()

_lt = C.post("/signup", data={"email": "limiar@t.com", "senha": "senha123", "nome": "L"}).json()["token"]
C.post("/event", data={"code": "LIMIAR", "brand": "L"}, headers=h(_lt))
_fa_original = rig._fa
try:
    rig._fa = _Detector(_Rosto(_E0, 300))
    g1 = C.post("/selfie", data={"event": "LIMIAR", "consent": "true"},
                files={"file": ("s.jpg", _jpg((10, 10, 10)), "image/jpeg")}).json()["guest_id"]

    rig._fa = _Detector(_Rosto(_vet(0.30), 120))
    r30 = C.post("/ingest", data={"event": "LIMIAR"}, headers=h(_lt),
                 files={"file": ("a.jpg", _jpg((20, 20, 20)), "image/jpeg")}).json()
    checa("foto a 0,30 NAO vai para a convidada (no 0,25 antigo, ia)", g1 in r30["matched_guests"], False)

    rig._fa = _Detector(_Rosto(_vet(0.45), 120))
    r45 = C.post("/ingest", data={"event": "LIMIAR"}, headers=h(_lt),
                 files={"file": ("b.jpg", _jpg((30, 30, 30)), "image/jpeg")}).json()
    checa("foto a 0,45 vai para a convidada", g1 in r45["matched_guests"], True)

    # o outro sentido (selfie chega DEPOIS das fotos, rig.py:/selfie) tem que obedecer igual
    rig._fa = _Detector(_Rosto(_E0, 300))
    m2 = C.post("/selfie", data={"event": "LIMIAR", "consent": "true"},
                files={"file": ("s2.jpg", _jpg((40, 40, 40)), "image/jpeg")}).json()["matches"]
    checa("selfie tardia recebe a foto de 0,45", r45["photo_id"] in m2, True)
    checa("selfie tardia NAO recebe a foto de 0,30", r30["photo_id"] in m2, False)

    # selfie com alguem MAIOR ao lado de alguem menor que o detector devolve PRIMEIRO:
    # antes, faces[0] = o menor (a pessoa de tras) virava "a convidada"
    rig._fa = _Detector(_Rosto(_E2, 60), _Rosto(_E0, 400))
    m3 = C.post("/selfie", data={"event": "LIMIAR", "consent": "true"},
                files={"file": ("s3.jpg", _jpg((50, 50, 50)), "image/jpeg")}).json()["matches"]
    checa("selfie registra o MAIOR rosto (recebe a foto da convidada)", r45["photo_id"] in m3, True)
finally:
    rig._fa = _fa_original

print("\n[31] AUDITORIA da entrega: por que esta foto foi para esta pessoa (ADR-0035)")
import store as _store

C.post("/event", data={"code": "AUDIT", "brand": "L"}, headers=h(_lt))
_fa_original = rig._fa
try:
    # a convidada chega PRIMEIRO: a foto que vier depois decide por "ingest"
    rig._fa = _Detector(_Rosto(_E0, 300))
    gA = C.post("/selfie", data={"event": "AUDIT", "consent": "true"},
                files={"file": ("a.jpg", _jpg((11, 11, 11)), "image/jpeg")}).json()["guest_id"]
    # foto com DOIS rostos: um a 0,30 e outro a 0,45. O score gravado tem que ser o MAIOR
    rig._fa = _Detector(_Rosto(_vet(0.30), 100), _Rosto(_vet(0.45), 200))
    p1 = C.post("/ingest", data={"event": "AUDIT"}, headers=h(_lt),
                files={"file": ("p1.jpg", _jpg((12, 12, 12)), "image/jpeg")}).json()["photo_id"]
    e1 = [r for r in _store.entregas_de("AUDIT") if r["guest_id"] == gA and r["photo_id"] == p1][0]
    checa("grava o MAIOR score da foto, nao o primeiro", round(e1["score"], 2), 0.45)
    checa("grava o limiar vigente na decisao", e1["limiar"], 0.40)
    checa("grava o modelo", e1["modelo"], "buffalo_s")
    checa("grava o caminho: a foto chegou depois", e1["via"], "ingest")
    checa("grava quando foi decidido", isinstance(e1["ts"], float) and e1["ts"] > 0, True)

    # agora o outro sentido: a foto ja existe e a selfie chega depois -> "selfie"
    rig._fa = _Detector(_Rosto(_E0, 300))
    gB = C.post("/selfie", data={"event": "AUDIT", "consent": "true"},
                files={"file": ("b.jpg", _jpg((13, 13, 13)), "image/jpeg")}).json()["guest_id"]
    e2 = [r for r in _store.entregas_de("AUDIT") if r["guest_id"] == gB and r["photo_id"] == p1][0]
    checa("grava o caminho: a selfie chegou depois", e2["via"], "selfie")
    checa("mesmo pela selfie, o score e o MAIOR rosto da foto", round(e2["score"], 2), 0.45)

    # a PRIMEIRA decisao fica: regravar nao reescreve a razao da entrega
    _store.salva_match(gA, p1, 0.99, 0.99, "outro", "ingest")
    _re = [r for r in _store.entregas_de("AUDIT") if r["guest_id"] == gA and r["photo_id"] == p1][0]
    checa("regravar nao reescreve o score da primeira entrega", round(_re["score"], 2), 0.45)

    # entrega ANTIGA (anterior a esta ADR) continua legivel, marcada como sem razao
    _store.salva_match("legado_teste", p1)
    _aud = C.get("/admin/entregas?event=AUDIT", headers=h(chefe)).json()
    checa("entrega antiga aparece como sem razao registrada", _aud["sem_razao_registrada"], 1)
    checa("resumo traz o menor score", round(_aud["score"]["min"], 2), 0.45)
    checa("resumo diz o limiar de hoje", _aud["limiar_atual"], 0.40)

    # portao: auditoria cruza convidado com foto -> so admin
    checa("anonimo NAO audita", C.get("/admin/entregas?event=AUDIT").status_code, 403)
    checa("fotografa comum NAO audita", C.get("/admin/entregas?event=AUDIT", headers=h(_lt)).status_code, 403)
    checa("admin audita", C.get("/admin/entregas?event=AUDIT", headers=h(chefe)).status_code, 200)

    # LGPD: o score e derivado de biometria -> sai junto com o titular (ADR-0029)
    C.post("/convidado/excluir", data={"guest_id": gA})
    checa("auditoria do convidado some quando ele exerce o direito de exclusao",
          any(r["guest_id"] == gA for r in _store.entregas_de("AUDIT")), False)
finally:
    rig._fa = _fa_original

print("\n[32] \"Nao sou eu\" (ADR-0037) + dois defeitos antigos de exclusao corrigidos")
_fa_original = rig._fa
try:
    C.post("/event", data={"code": "NSE", "brand": "L"}, headers=h(_lt))
    rig._fa = _Detector(_Rosto(_E0, 300))
    gN = C.post("/selfie", data={"event": "NSE", "consent": "true"},
                files={"file": ("n1.jpg", _jpg((61, 61, 61)), "image/jpeg")}).json()["guest_id"]
    gOutro = C.post("/selfie", data={"event": "NSE", "consent": "true"},
                    files={"file": ("n2.jpg", _jpg((62, 62, 62)), "image/jpeg")}).json()["guest_id"]
    rig._fa = _Detector(_Rosto(_vet(0.46), 150))
    pN = C.post("/ingest", data={"event": "NSE"}, headers=h(_lt),
                files={"file": ("pn.jpg", _jpg((63, 63, 63)), "image/jpeg")}).json()["photo_id"]
    _feed = lambda g: C.get(f"/feed?event=NSE&guest_id={g}").json()["photos"]
    checa("a foto chegou para as duas convidadas", pN in _feed(gN) and pN in _feed(gOutro), True)

    _nse = lambda **d: C.post("/convidado/nao-sou-eu", data=d)
    checa("convidado de outro evento nao recusa aqui",
          _nse(event="NSE", guest_id=g1, photo_id=pN).status_code, 404)
    checa("foto que nao e do evento nao se recusa",
          _nse(event="NSE", guest_id=gN, photo_id="nao-existe").status_code, 404)
    checa("evento inexistente nao e criado pela recusa",
          (_nse(event="NAOEXISTE", guest_id=gN, photo_id=pN).status_code,
           rig.store.evento("NAOEXISTE")), (404, None))

    checa("recusa aceita", _nse(event="NSE", guest_id=gN, photo_id=pN).status_code, 200)
    checa("a foto SAI da galeria de quem recusou", pN in _feed(gN), False)
    checa("...e FICA na de quem nao recusou", pN in _feed(gOutro), True)
    checa("...e continua na festa (aba Todas)",
          any(p["id"] == pN for p in C.get("/photos?event=NSE").json()["photos"]), True)
    checa("recusar de novo nao quebra (ja nao esta na galeria)",
          _nse(event="NSE", guest_id=gN, photo_id=pN).status_code, 404)

    _r = [r for r in rig.store.rejeicoes_de("NSE") if r["guest_id"] == gN]
    checa("a recusa guarda o score que fez a foto chegar (dado de calibragem)",
          (len(_r), round(_r[0]["score"], 2) if _r else None, _r[0]["limiar"] if _r else None),
          (1, 0.46, 0.40))
    _aud = C.get("/admin/entregas?event=NSE", headers=h(chefe)).json()
    checa("o admin ve a recusa ao lado das entregas", (_aud["recusadas"], _aud["entregas"]), (1, 1))

    # trava ESTRUTURAL: nenhum caminho que decide entrega pode devolver uma foto recusada
    rig.store.salva_match(gN, pN, 0.99, 0.40, "buffalo_s", "ingest")
    checa("entrega recusada nunca volta, nem gravando direto", pN in _feed(gN), False)

    # LGPD: a recusa carrega score derivado de biometria -> sai com o titular
    C.post("/convidado/excluir", data={"guest_id": gN})
    checa("a recusa some quando o titular exerce o direito de exclusao",
          any(r["guest_id"] == gN for r in rig.store.rejeicoes_de("NSE")), False)

    # DEFEITO ANTIGO 1: apagar o evento deixava as entregas orfas no banco, com score
    C.post("/event", data={"code": "ORFA", "brand": "L"}, headers=h(_lt))
    rig._fa = _Detector(_Rosto(_E0, 300))
    gO = C.post("/selfie", data={"event": "ORFA", "consent": "true"},
                files={"file": ("o1.jpg", _jpg((71, 71, 71)), "image/jpeg")}).json()["guest_id"]
    rig._fa = _Detector(_Rosto(_vet(0.9), 150))
    pO = C.post("/ingest", data={"event": "ORFA"}, headers=h(_lt),
                files={"file": ("po.jpg", _jpg((72, 72, 72)), "image/jpeg")}).json()["photo_id"]
    C.post("/event/delete", data={"code": "ORFA"}, headers=h(_lt))
    checa("apagar o evento apaga as entregas dele (antes ficavam orfas, com score)",
          rig.store.q("SELECT COUNT(*) n FROM match WHERE guest_id=? OR photo_id=?", (gO, pO), "one")["n"], 0)

    # DEFEITO ANTIGO 2: a dona do evento A apagava rostos e entregas de uma foto do evento B
    _outra = C.post("/signup", data={"email": "vizinha@t.com", "senha": "senha123", "nome": "V"}).json()["token"]
    C.post("/event", data={"code": "VIZ", "brand": "V"}, headers=h(_outra))
    C.post("/photo/delete", data={"event": "VIZ", "photo_id": pN}, headers=h(_outra))
    checa("apagar com o id de foto de OUTRO evento nao toca na foto alheia",
          (pN in _feed(gOutro), rig.store.q("SELECT COUNT(*) n FROM face WHERE photo_id=?", (pN,), "one")["n"] > 0),
          (True, True))
finally:
    rig._fa = _fa_original

print("\n[33] Expiracao limpa ORFAOS (o que o defeito antigo deixou em producao)")
# simula exatamente o estado que o apaga_evento antigo deixava: entrega e rosto cuja base
# sumiu — e, ao lado, dado LEGITIMO que tem que sobreviver
_s = rig.store
_s.q("INSERT INTO match(guest_id,photo_id,score) VALUES('g-sumiu','p-sumiu',0.7)")
_s.q("INSERT INTO match(guest_id,photo_id,score) VALUES(?, 'p-sumiu', 0.6)", (gOutro,))
_s.q("INSERT INTO rejeicao(guest_id,photo_id,score) VALUES('g-sumiu', ?, 0.5)", (pN,))
_s.q("INSERT INTO face(photo_id,event_code,emb) VALUES('p-sumiu','X',x'00')")
_s.q("INSERT INTO contact(event_code,guest_id,nome,contato,ts) VALUES('NSE','g-sumiu','Ana','x',?)", (time.time(),))
_antes_legit = (pN in _feed(gOutro),
                _s.q("SELECT COUNT(*) n FROM face WHERE photo_id=?", (pN,), "one")["n"])
_r = _s.expirar()
# >= 4, nao == 4: o banco da suite ja tinha um orfao legitimo — a entrega de "legado_teste"
# gravada na secao [31] para um convidado que nunca existiu. Pega-lo tambem e o correto.
checa("a expiracao conta os orfaos que limpou (os 4 plantados, pelo menos)", _r.get("orfaos", 0) >= 4, True)
checa("nao sobra entrega, recusa nem rosto orfao",
      [_s.q(f"SELECT COUNT(*) n FROM {t} WHERE {c}", (), "one")["n"] for t, c in (
          ("match", "photo_id='p-sumiu' OR guest_id='g-sumiu'"),
          ("rejeicao", "guest_id='g-sumiu'"),
          ("face", "photo_id='p-sumiu'"))], [0, 0, 0])
checa("dado LEGITIMO sobrevive (entrega e rostos da foto que existe)",
      (pN in _feed(gOutro), _s.q("SELECT COUNT(*) n FROM face WHERE photo_id=?", (pN,), "one")["n"]),
      _antes_legit)
checa("contato deixado de proposito NAO e tratado como orfao",
      _s.q("SELECT COUNT(*) n FROM contact WHERE guest_id='g-sumiu'", (), "one")["n"], 1)
checa("rodar de novo nao acha mais nada", _s.expirar().get("orfaos"), 0)

print("\n[34] Admin exclui conta e TUDO dela — nada sobra, e as outras contas nao sofrem")
# O [10] so conferia conta, fotos e sessao. "Apagar tudo" (decisao do dono, 2026-09-21,
# album de uma empresa) inclui o que e mais sensivel: rosto, convidado, entrega, recusa e
# contato. Montado com todos eles para provar que a cascata alcanca cada um.
_fa_original = rig._fa
try:
    _al = C.post("/signup", data={"email": "album@t.com", "senha": "senha123", "nome": "A"}).json()["token"]
    C.post("/event", data={"code": "ALB1", "brand": "A"}, headers=h(_al))
    rig._fa = _Detector(_Rosto(_E0, 300))
    gA1 = C.post("/selfie", data={"event": "ALB1", "consent": "true", "nome": "Cliente", "contato": "x@y.z"},
                 files={"file": ("a1.jpg", _jpg((81, 81, 81)), "image/jpeg")}).json()["guest_id"]
    gA2 = C.post("/selfie", data={"event": "ALB1", "consent": "true"},
                 files={"file": ("a2.jpg", _jpg((82, 82, 82)), "image/jpeg")}).json()["guest_id"]
    rig._fa = _Detector(_Rosto(_vet(0.8), 150))
    pA = C.post("/ingest", data={"event": "ALB1"}, headers=h(_al),
                files={"file": ("pa.jpg", _jpg((83, 83, 83)), "image/jpeg")}).json()["photo_id"]
    C.post("/convidado/nao-sou-eu", data={"event": "ALB1", "guest_id": gA2, "photo_id": pA})
    _conta = lambda: {t: _s.q(f"SELECT COUNT(*) n FROM {t} WHERE {c}", a, "one")["n"] for t, c, a in (
        ("photo", "event_code=?", ("ALB1",)), ("face", "event_code=?", ("ALB1",)),
        ("guest", "event_code=?", ("ALB1",)), ("contact", "event_code=?", ("ALB1",)),
        ("match", "photo_id=?", (pA,)), ("rejeicao", "photo_id=?", (pA,)),
        ("event", "code=?", ("ALB1",)), ("session", "email=?", ("album@t.com",)),
        ("photographer", "email=?", ("album@t.com",)))}
    checa("o cenario tem de tudo antes (foto, rosto, convidado, contato, entrega, recusa)",
          all(v > 0 for v in _conta().values()), True)
    _outras_antes = (pN in _feed(gOutro), _s.evento("NSE") is not None)
    checa("admin exclui", C.post("/admin/conta/excluir", data={"email": "album@t.com"},
                                 headers=h(chefe)).status_code, 200)
    checa("NADA da conta sobra (conta, sessao, evento, foto, rosto, convidado, contato, entrega, recusa)",
          {t: v for t, v in _conta().items() if v}, {})
    checa("as outras contas nao sofrem", (pN in _feed(gOutro), _s.evento("NSE") is not None), _outras_antes)
    checa("excluir de novo diz que nao existe", C.post("/admin/conta/excluir", data={"email": "album@t.com"},
                                                       headers=h(chefe)).status_code, 404)
finally:
    rig._fa = _fa_original

print("\n[35] limites de entrada: tamanho, tipo e freio (a VM tem 1 GB)")
_lim = C.post("/signup", data={"email": "limites@t.com", "senha": "senha123", "nome": "Lim"}).json()["token"]
C.post("/event", data={"code": "LIMT", "brand": "Lim"}, headers=h(_lim))
rig._fa = _Detector(_Rosto(_E0, 300))

_gigante = b"\xff\xd8\xff" + b"\x00" * (rig.MAX_FOTO_BYTES + 1)
_r = C.post("/ingest", data={"event": "LIMT"}, headers=h(_lim),
            files={"file": ("gigante.jpg", _gigante, "image/jpeg")})
checa("foto acima do limite e recusada (413)", _r.status_code, 413)
checa("o limite da foto esta declarado", rig.MAX_FOTO_BYTES >= 5 * 1024 * 1024, True)

_r = C.post("/ingest", data={"event": "LIMT"}, headers=h(_lim),
            files={"file": ("doc.pdf", b"%PDF-1.4 nao sou foto", "application/pdf")})
checa("arquivo que nao e imagem e recusado (415)", _r.status_code, 415)

_r = C.post("/ingest", data={"event": "LIMT"}, headers=h(_lim),
            files={"file": ("ok.jpg", _jpg((31, 32, 33)), "image/jpeg")})
checa("foto normal continua entrando", _r.status_code, 200)

_grande_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * (rig.MAX_SELFIE_BYTES + 1)
_r = C.post("/selfie", data={"event": "LIMT", "consent": "true"},
            files={"file": ("selfie.png", _grande_png, "image/png")})
checa("selfie acima do limite e recusada (413)", _r.status_code, 413)
checa("selfie tem limite menor que a foto", rig.MAX_SELFIE_BYTES < rig.MAX_FOTO_BYTES, True)

_r = C.post("/selfie", data={"event": "LIMT", "consent": "true"},
            files={"file": ("x.txt", b"nem imagem sou", "text/plain")})
checa("selfie que nao e imagem e recusada (415)", _r.status_code, 415)

# Freio: cada selfie custa ~1 s de CPU no reconhecimento. Sem freio, quem tem o codigo do
# evento derruba a VM sozinho. O numero e folgado: convidado real tira uma ou duas.
rig._selfies_por_ip.clear()
_status = [C.post("/selfie", data={"event": "LIMT", "consent": "true"},
                  files={"file": ("s.jpg", _jpg((40 + i, 40, 40)), "image/jpeg")}).status_code
           for i in range(rig.LIMITE_SELFIES + 2)]
checa("as primeiras selfies passam", _status[:rig.LIMITE_SELFIES].count(200), rig.LIMITE_SELFIES)
checa("depois do limite, freia (429)", _status[-1], 429)
rig._selfies_por_ip.clear()

print("\n[36] espera longa: a foto chega sem o app ficar perguntando")
# A medicao de 2026-09-23 mostrou que o processamento e ~1,5% do tempo percebido: o resto
# era esperar a proxima pergunta (2,5 s). Aqui o servidor SEGURA a pergunta ate ter
# resposta -- uma pergunta so, que volta no instante da entrega.
_esp = C.post("/signup", data={"email": "espera@t.com", "senha": "senha123", "nome": "Esp"}).json()["token"]
C.post("/event", data={"code": "ESPR", "brand": "Esp"}, headers=h(_esp))
rig._fa = _Detector(_Rosto(_E0, 300))
rig._selfies_por_ip.clear()
_gesp = C.post("/selfie", data={"event": "ESPR", "consent": "true"},
               files={"file": ("s.jpg", _jpg((70, 70, 70)), "image/jpeg")}).json()["guest_id"]

_r = C.get("/feed/espera", params={"event": "ESPR", "guest_id": _gesp, "desde": 0, "max_espera": 1})
checa("a primeira chamada volta na hora, com a versao do evento", _r.status_code, 200)
_v0 = _r.json()["versao"]
checa("versao e um numero", isinstance(_v0, int), True)

_t0 = time.time()
_r = C.get("/feed/espera", params={"event": "ESPR", "guest_id": _gesp, "desde": _v0, "max_espera": 1})
_dt = time.time() - _t0
checa("sem foto nova, ela espera e volta sem novidade", (_r.status_code, _r.json()["versao"]), (200, _v0))
checa("a espera respeita o teto pedido (1 s)", 0.8 < _dt < 3.0, True)

rig._fa = _Detector(_Rosto(_vet(0.9), 150))
C.post("/ingest", data={"event": "ESPR"}, headers=h(_esp),
       files={"file": ("p.jpg", _jpg((71, 71, 71)), "image/jpeg")})
_t0 = time.time()
_r = C.get("/feed/espera", params={"event": "ESPR", "guest_id": _gesp, "desde": _v0, "max_espera": 5})
_dt = time.time() - _t0
checa("com foto nova, volta na hora (sem esperar o teto)", _dt < 1.0, True)
checa("a versao subiu", _r.json()["versao"] > _v0, True)
checa("a foto entregue veio junto", len(_r.json()["photos"]) >= 1, True)

# leitura NAO cria evento (mesma regra do /feed: um celular com a galeria aberta de um
# evento apagado nao pode ressuscita-lo -- ja aconteceu em producao).
checa("evento que nao existe: 404 e nada criado",
      (C.get("/feed/espera", params={"event": "NAOEX", "guest_id": "x", "desde": 0, "max_espera": 1}).status_code,
       _s.evento("NAOEX")), (404, None))
checa("o teto de espera e limitado pelo servidor", rig.MAX_ESPERA_S <= 60, True)

print("\n[37] evento-demonstracao: existe por 1 hora e some com tudo dentro")
# Para mostrar o Foton numa mesa sem deixar a selfie de ninguem guardada. A limpeza da
# LGPD roda a cada 12 h -- por isso a demonstracao tem varredura propria, de 60 s.
checa("sem login nao cria demonstracao", C.post("/evento/demo").status_code, 401)
_dmt = C.post("/signup", data={"email": "demo@t.com", "senha": "senha123", "nome": "Demo"}).json()["token"]
_agora = time.time()
_rd = C.post("/evento/demo", headers=h(_dmt))
checa("com login cria", _rd.status_code, 200)
_dm = _rd.json()
checa("codigo de 4 letras", bool(__import__("re").fullmatch(r"[A-Z]{4}", _dm["code"])), True)
checa("vence em 1 hora", abs(_dm["expira_em"] - (_agora + rig.DEMO_DURACAO_S)) < 60, True)
checa("a duracao e 1 hora", rig.DEMO_DURACAO_S, 3600)
checa("varredura de no maximo 60 s", rig.VARREDURA_DEMO_S <= 60, True)
checa("o evento e da dona da demonstracao", _s.evento(_dm["code"])["dono"], "demo@t.com")
C.post("/event", data={"code": "NORM", "brand": "Demo"}, headers=h(_dmt))
checa("evento normal nao vence", _s.evento("NORM")["expira_em"], None)
checa("o convidado ve que e demonstracao", C.get("/stats", params={"event": _dm["code"]}).json().get("expira_em") is not None, True)

# povoa a demonstracao: convidado com contato, foto, entrega
rig._fa = _Detector(_Rosto(_E0, 300)); rig._selfies_por_ip.clear()
_gd = C.post("/selfie", data={"event": _dm["code"], "consent": "true", "nome": "Visita", "contato": "x@y.z"},
             files={"file": ("s.jpg", _jpg((90, 90, 90)), "image/jpeg")}).json()["guest_id"]
rig._fa = _Detector(_Rosto(_vet(0.9), 150))
_pd = C.post("/ingest", data={"event": _dm["code"]}, headers=h(_dmt),
             files={"file": ("p.jpg", _jpg((91, 91, 91)), "image/jpeg")}).json()["photo_id"]
_cd = _dm["code"]
_tudo = lambda: {t: _s.q(f"SELECT COUNT(*) n FROM {t} WHERE {c}", a, "one")["n"] for t, c, a in (
    ("photo", "event_code=?", (_cd,)), ("face", "event_code=?", (_cd,)), ("guest", "event_code=?", (_cd,)),
    ("contact", "event_code=?", (_cd,)), ("match", "photo_id=?", (_pd,)), ("event", "code=?", (_cd,)))}
checa("antes de vencer tem de tudo", all(v > 0 for v in _tudo().values()), True)
checa("antes de vencer a varredura nao apaga nada", _s.apaga_vencidos(), 0)

_s.q("UPDATE event SET expira_em=? WHERE code=?", (time.time() - 1, _cd))
checa("vencido, a varredura apaga 1 evento", _s.apaga_vencidos(), 1)
checa("NADA da demonstracao sobra (foto, rosto, convidado, contato, entrega, evento)",
      {t: v for t, v in _tudo().items() if v}, {})
checa("o evento normal continua", _s.evento("NORM") is not None, True)
checa("varrer de novo nao acha nada", _s.apaga_vencidos(), 0)

print("\n[38] o reconhecimento ve a foto ORIGINAL; o convidado recebe a TRATADA (ADR-0044)")
# Decisao do dono (2026-09-23): filtro entra DEPOIS do reconhecimento. Antes, detect_embed
# rodava na foto ja com look E marca d'agua -- a marca no canto podia cobrir um rosto.
class _Gravador:
    def __init__(self, rosto): self.rosto, self.visto = rosto, None
    def get(self, bgr): self.visto = bgr; return [self.rosto]

_fl = C.post("/signup", data={"email": "filtro@t.com", "senha": "senha123", "nome": "Fil",
                              "marca": "ESTUDIO LUZ"}).json()["token"]
C.post("/event", data={"code": "FILT", "brand": "ESTUDIO LUZ"}, headers=h(_fl))
checa("look preto e branco ligado na conta", C.post("/conta/look", data={"look": "pb"}, headers=h(_fl)).status_code, 200)

_grav = _Gravador(_Rosto(_E0, 300)); rig._fa = _grav
_b = io.BytesIO(); Image.new("RGB", (400, 300), (200, 40, 40)).save(_b, "JPEG", quality=95)
_pf = C.post("/ingest", data={"event": "FILT"}, headers=h(_fl),
             files={"file": ("vermelha.jpg", _b.getvalue(), "image/jpeg")}).json()["photo_id"]
_v = _grav.visto                                    # BGR, como o detector recebe
checa("o detector recebeu uma imagem", _v is not None, True)
# Este arquivo troca o cv2 por um duble que devolve PRETO 10x10. Se o detector recebesse
# o resultado do cv2.imdecode, as checagens abaixo olhariam para um quadro preto e nao
# provariam nada. A foto de verdade tem 400x300.
checa("o detector viu a foto de verdade, nao o duble do cv2", tuple(_v.shape[:2]), (300, 400))
checa("o detector viu COR: o look preto e branco nao foi aplicado antes",
      int(_v[:, :, 2].mean()) - int(_v[:, :, 1].mean()) > 100, True)
# A foto e vermelho chapado: o canal verde fica ~40 em TODO lugar. Letra branca da marca
# d'agua, em qualquer canto, levaria o verde para perto de 200. (A primeira versao olhava
# so um recorte do canto e passava no codigo errado -- teste que nao reprova nao prova.)
checa("o detector viu a foto sem marca d'agua em lugar nenhum", int(_v[:, :, 1].max()) < 100, True)

_entregue = Image.open(io.BytesIO(C.get(f"/img/FILT/{_pf}.jpg").content)).convert("RGB")
_r, _g, _bb = [sum(c) / len(c) for c in zip(*list(_entregue.getdata())[::97])]
checa("o convidado recebe COM o look (preto e branco)", abs(_r - _g) < 12 and abs(_g - _bb) < 12, True)
C.post("/conta/look", data={"look": ""}, headers=h(_fl))

print("\n[39] foto de referencia (photo.oculta): chega para a pessoa, nao entra no album da festa")
# Roteiro de abordagem (PRODUTO 3b): "posso tirar uma foto sua?" -> selfie -> "suas fotos ja
# estao no seu celular". A foto da porta nao pode poluir "Todas da festa".
_rf = C.post("/signup", data={"email": "ref@t.com", "senha": "senha123", "nome": "Ref"}).json()["token"]
_ou = C.post("/signup", data={"email": "outra-ref@t.com", "senha": "senha123", "nome": "Outra"}).json()["token"]
C.post("/event", data={"code": "REFE", "brand": "Ref"}, headers=h(_rf))
rig._fa = _Detector(_Rosto(_E0, 300)); rig._selfies_por_ip.clear()
_gr = C.post("/selfie", data={"event": "REFE", "consent": "true"},
             files={"file": ("s.jpg", _jpg((110, 110, 110)), "image/jpeg")}).json()["guest_id"]
rig._fa = _Detector(_Rosto(_vet(0.9), 150))
_pref = C.post("/ingest", data={"event": "REFE", "referencia": "true"}, headers=h(_rf),
               files={"file": ("porta.jpg", _jpg((111, 111, 111)), "image/jpeg")}).json()["photo_id"]
_pnor = C.post("/ingest", data={"event": "REFE"}, headers=h(_rf),
               files={"file": ("festa.jpg", _jpg((112, 112, 112)), "image/jpeg")}).json()["photo_id"]

_pub = [p["id"] for p in C.get("/photos", params={"event": "REFE"}).json()["photos"]]
checa("a foto normal aparece em 'Todas da festa'", _pnor in _pub, True)
checa("a foto de referencia NAO aparece em 'Todas da festa'", _pref in _pub, False)
_dona = {p["id"]: p.get("oculta") for p in C.get("/photos", params={"event": "REFE"}, headers=h(_rf)).json()["photos"]}
checa("a dona do evento ve a de referencia, marcada", _dona.get(_pref), True)
checa("outra fotografa nao ve a de referencia",
      _pref in [p["id"] for p in C.get("/photos", params={"event": "REFE"}, headers=h(_ou)).json()["photos"]], False)
checa("a pessoa recebe a propria foto de referencia (o momento do roteiro)",
      _pref in C.get("/feed", params={"event": "REFE", "guest_id": _gr}).json()["photos"], True)
checa("o contador publico de fotos nao conta a de referencia",
      C.get("/stats", params={"event": "REFE"}).json()["photos"], 1)
checa("foto normal nasce visivel", _s.q("SELECT oculta FROM photo WHERE id=?", (_pnor,), "one")["oculta"], 0)

print("\n[40] instrumentacao por trecho (ADR-0046): T0 disparo ... T5 na tela, sem inventar nada")
import json as _json, sqlite3 as _sqlite3
def _jpg_exif(cor, dto="2026:09:28 14:03:21", sub="37", make="Canon", model="Canon EOS R8"):
    im = Image.new("RGB", (200, 200), cor); ex = Image.Exif()
    ex[0x010F] = make; ex[0x0110] = model
    ifd = ex.get_ifd(0x8769); ifd[0x9003] = dto
    if sub: ifd[0x9291] = sub
    b = io.BytesIO(); im.save(b, "JPEG", exif=ex.tobytes()); return b.getvalue()
def _med(pid):
    r = _s.q("SELECT * FROM medida_foto WHERE photo_id=?", (pid,), "one")
    return dict(r) if r else None

_ag = C.get("/agora")
checa("/agora devolve a hora do servidor", _ag.status_code == 200 and abs(_ag.json()["t"] - time.time()) < 5, True)

_md = C.post("/signup", data={"email": "med@t.com", "senha": "senha123", "nome": "Med"}).json()["token"]
_mo = C.post("/signup", data={"email": "med-outra@t.com", "senha": "senha123", "nome": "Outra"}).json()["token"]
C.post("/event", data={"code": "MEDE", "brand": "Med"}, headers=h(_md))
rig._fa = _Detector(_Rosto(_E0, 300)); rig._selfies_por_ip.clear()
_mg1 = C.post("/selfie", data={"event": "MEDE", "consent": "true", "nome": "Bia", "contato": "11999"},
              files={"file": ("s.jpg", _jpg((120, 120, 120)), "image/jpeg")}).json()["guest_id"]
_mg2 = C.post("/selfie", data={"event": "MEDE", "consent": "true"},
              files={"file": ("s.jpg", _jpg((121, 121, 121)), "image/jpeg")}).json()["guest_id"]
rig._fa = _Detector(_Rosto(_vet(0.9), 150))            # casa com as duas selfies

# 1) cada trecho grava o seu horario (o aparelho manda T0..T2; o servidor carimba T3 e T4)
_antes = time.time()
_r1 = C.post("/ingest", headers=h(_md), data={
    "event": "MEDE", "m_t0": "2026:09:28 14:03:21.37", "m_camera": "Canon EOS R8",
    "m_t1": "1790000000.5", "m_tapp": "1790000003.25", "m_t2": "1790000004.0", "m_tentativa": "2",
    "m_via": "compartilhar", "m_relogio": "-812.5", "m_rtt": "64"},
    files={"file": ("IMG_1234.JPG", _jpg_exif((130, 130, 130)), "image/jpeg")})
_p1 = _r1.json()["photo_id"]; _m1 = _med(_p1) or {}
checa("T0 fica como o EXIF cru, relogio da camera", _m1.get("t0_exif"), "2026:09:28 14:03:21.37")
checa("T0 lido no aparelho, antes de reduzir", _m1.get("t0_fonte"), "aparelho")
checa("camera registrada (a calibracao e por camera)", _m1.get("camera"), "Canon EOS R8")
checa("numero de sequencia sai do nome do arquivo", _m1.get("seq"), 1234)
checa("T1, entrada no app e T2 ficam como o celular mandou",
      (_m1.get("t1_arquivo"), _m1.get("t_app"), _m1.get("t2_envio")), (1790000000.5, 1790000003.25, 1790000004.0))
checa("tentativa, via e relogio do celular", (_m1.get("tentativa"), _m1.get("via"), _m1.get("relogio_ms"), _m1.get("rtt_ms")),
      (2, "compartilhar", -812.5, 64.0))
checa("T3 carimbado pelo servidor na chegada", _antes <= (_m1.get("t3_recebida") or 0) <= time.time(), True)
checa("T4 depois de T3 (pronta: salva, entregue, feed acordado)", (_m1.get("t3_recebida") or 1) <= (_m1.get("t4_pronta") or 0), True)
checa("o nome do arquivo nao e guardado", "IMG_1234" in _json.dumps(_m1), False)

# 3) EXIF lido no servidor quando o aparelho nao mandou (foto pequena, FTP, app antigo)
_p2 = C.post("/ingest", headers=h(_md), data={"event": "MEDE"},
             files={"file": ("x.jpg", _jpg_exif((131, 131, 131), dto="2026:09:28 14:05:00", sub=""), "image/jpeg")}).json()["photo_id"]
checa("sem m_t0, o servidor le o EXIF dos bytes", (_med(_p2) or {}).get("t0_exif"), "2026:09:28 14:05:00")
checa("e marca a fonte como servidor", (_med(_p2) or {}).get("t0_fonte"), "servidor")

# 4) sem EXIF e sem m_t0: T0 NAO existe (nunca inventar)
_p3 = C.post("/ingest", headers=h(_md), data={"event": "MEDE"},
             files={"file": ("y.jpg", _jpg((132, 132, 132)), "image/jpeg")}).json()["photo_id"]
checa("ausencia de T0 nao inventa T0", ((_med(_p3) or {}).get("t0_exif"), (_med(_p3) or {}).get("t0_fonte")), (None, None))
checa("sem os campos do aparelho, T1/T2 ficam vazios", ((_med(_p3) or {}).get("t1_arquivo"), (_med(_p3) or {}).get("t2_envio")), (None, None))
checa("T3/T4 existem mesmo sem o aparelho mandar nada", bool((_med(_p3) or {}).get("t3_recebida") and (_med(_p3) or {}).get("t4_pronta")), True)

# 7) sem dado novo, o /ingest responde exatamente como antes
checa("a resposta do /ingest nao mudou de forma",
      sorted(C.post("/ingest", headers=h(_md), data={"event": "MEDE"},
                    files={"file": ("z.jpg", _jpg((133, 133, 133)), "image/jpeg")}).json().keys()),
      sorted(["photo_id", "n_faces", "dims", "duplicada", "processing_ms", "latency_ms", "matched_guests"]))
_lixo = C.post("/ingest", headers=h(_md), data={"event": "MEDE", "m_t0": "<script>", "m_t2": "abc",
                                                  "m_camera": "C" * 300, "m_tentativa": "-4", "m_via": "x" * 80},
               files={"file": ("w.jpg", _jpg((134, 134, 134)), "image/jpeg")})
_ml = _med(_lixo.json()["photo_id"]) or {}
checa("campo do aparelho mal formado nao derruba o envio", _lixo.status_code, 200)
checa("e vira vazio, nao lixo no banco", (_ml.get("t0_exif"), _ml.get("t2_envio"), _ml.get("tentativa")), (None, None, None))
checa("texto do aparelho tem teto", len(_ml.get("camera") or "") <= 64 and len(_ml.get("via") or "") <= 16, True)

# 2/3) duplicata nao cria segunda cadeia
_rd = C.post("/ingest", headers=h(_md), data={"event": "MEDE", "m_t2": "1790009999.0", "m_tentativa": "1"},
             files={"file": ("IMG_1234.JPG", _jpg_exif((130, 130, 130)), "image/jpeg")}).json()
checa("a mesma foto de novo e duplicata", (_rd["duplicada"], _rd["photo_id"]), (True, _p1))
checa("duplicata nao cria outra linha de medida",
      _s.q("SELECT COUNT(*) n FROM medida_foto WHERE photo_id=?", (_p1,), "one")["n"], 1)
checa("a primeira cadeia fica intacta (T2 da primeira vez)", (_med(_p1) or {}).get("t2_envio"), 1790000004.0)
checa("e a duplicata fica contada", (_med(_p1) or {}).get("duplicatas"), 1)

# T5: so o aparelho do convidado diz quando a foto apareceu na tela
_t5 = time.time() - 1.0
_rt = C.post("/medida/tela", json={"event": "MEDE", "guest_id": _mg1, "photo_id": _p1, "t5": _t5,
                                   "relogio_ms": 120.0, "rtt_ms": 80.0, "origem": "ao_vivo"})
checa("aviso de tela aceito para foto entregue a ela", _rt.status_code, 200)
_tl = dict(_s.q("SELECT * FROM medida_tela WHERE guest_id=? AND photo_id=?", (_mg1, _p1), "one") or {})
checa("T5 fica como o aparelho mediu", (_tl.get("t5_tela"), _tl.get("origem")), (_t5, "ao_vivo"))
checa("e a chegada do aviso fica separada (limite superior)", _t5 <= (_tl.get("t5_recebida") or 0) <= time.time(), True)
C.post("/medida/tela", json={"event": "MEDE", "guest_id": _mg1, "photo_id": _p1, "t5": _t5 + 50, "origem": "retorno"})
checa("a PRIMEIRA aparicao vale; repetir nao sobrescreve",
      _s.q("SELECT t5_tela FROM medida_tela WHERE guest_id=? AND photo_id=?", (_mg1, _p1), "one")["t5_tela"], _t5)
_pnao = C.post("/ingest", headers=h(_md), data={"event": "MEDE"},
               files={"file": ("n.jpg", _jpg((135, 135, 135)), "image/jpeg")}).json()["photo_id"]
_s.q("DELETE FROM match WHERE photo_id=?", (_pnao,))                     # foto NAO entregue a ninguem
checa("aviso de foto que nao foi entregue a ela e recusado",
      C.post("/medida/tela", json={"event": "MEDE", "guest_id": _mg1, "photo_id": _pnao, "t5": _t5}).status_code, 403)
checa("aviso de convidado de outro evento e recusado",
      C.post("/medida/tela", json={"event": "REFE", "guest_id": _mg1, "photo_id": _p1, "t5": _t5}).status_code, 403)

# 5) sem aviso, nao ha entrega na tela (match.ts NAO vira T5)
_ex = C.get("/medidas", params={"event": "MEDE"}, headers=h(_md))
checa("export da cadeia para a dona do evento", _ex.status_code, 200)
_ej = _ex.json(); _f1 = next((f for f in _ej.get("fotos", []) if f["photo_id"] == _p1), {})
checa("uma foto se correlaciona do EXIF ate a tela",
      (_f1.get("t0_exif"), _f1.get("t2_envio"), bool(_f1.get("t3_recebida")), bool(_f1.get("t4_pronta")),
       [t.get("t5_tela") for t in _f1.get("telas", [])]),
      ("2026:09:28 14:03:21.37", 1790000004.0, True, True, [_t5]))
checa("entregue a duas pessoas, mas so uma avisou: uma tela so", len(_f1.get("telas", [])), 1)
checa("sem aviso, a outra entrega fica sem T5", _f1.get("entregas"), 2)
_ftxt = _json.dumps(_ej)
checa("export sem guest_id", _mg1 in _ftxt or _mg2 in _ftxt, False)
checa("export sem contato nem nome", "11999" in _ftxt or "Bia" in _ftxt, False)
checa("export sem endereco de imagem", "/img/" in _ftxt, False)
checa("convidado vira apelido do proprio export", sorted(c["c"] for c in _ej.get("convidados", [])), ["c1", "c2"])
checa("outra fotografa nao exporta o evento dos outros",
      C.get("/medidas", params={"event": "MEDE"}, headers=h(_mo)).status_code, 403)
checa("sem login nao exporta", C.get("/medidas", params={"event": "MEDE"}).status_code in (401, 403), True)

# adesao: abriu o link (contador, sem id) x fez selfie
C.post("/medida/abriu", json={"event": "MEDE"}); C.post("/medida/abriu", json={"event": "MEDE"})
checa("aberturas contadas no evento", _s.q("SELECT aberturas FROM event WHERE code='MEDE'", (), "one")["aberturas"], 2)
C.post("/medida/abriu", json={"event": "NAOEXISTE"})
checa("abrir evento inexistente nao cria evento", _s.evento("NAOEXISTE"), None)
checa("o export traz o funil abriu x selfie", (_ej.get("aberturas") is not None, len(_ej.get("convidados", []))), (True, 2))

# 6) retencao: morre com a base, e tem teto de 30 dias
_s.apaga_foto("MEDE", _p3)
checa("foto apagada leva a medida junto", _med(_p3), None)
_s.apagar_dados_do_convidado(_mg1)
checa("'apagar meus dados' leva os avisos de tela do convidado",
      _s.q("SELECT COUNT(*) n FROM medida_tela WHERE guest_id=?", (_mg1,), "one")["n"], 0)
_velho = time.time() - 31 * 86400
_s.q("UPDATE medida_foto SET criado=? WHERE photo_id=?", (_velho, _p2))
_s.q("INSERT OR IGNORE INTO medida_tela(guest_id,photo_id,event_code,t5_tela,t5_recebida,origem) VALUES('fantasma',?,'MEDE',1,?, 'ao_vivo')", (_p1, time.time()))
_s.expirar()
checa("medida com mais de 30 dias sai na varredura", _med(_p2), None)
checa("medida recente fica", _med(_p1) is not None, True)
checa("aviso de tela orfao (convidado que nao existe) sai", _s.q("SELECT COUNT(*) n FROM medida_tela WHERE guest_id='fantasma'", (), "one")["n"], 0)
_s.apaga_evento("MEDE")
checa("evento apagado leva todas as medidas",
      (_s.q("SELECT COUNT(*) n FROM medida_foto WHERE event_code='MEDE'", (), "one")["n"],
       _s.q("SELECT COUNT(*) n FROM medida_tela WHERE event_code='MEDE'", (), "one")["n"]), (0, 0))

# 7) migracao: banco antigo (sem as tabelas novas) ganha as tabelas e nada muda nele
_velho_db = os.path.join(tempfile.mkdtemp(), "antigo.db")
_cv = _sqlite3.connect(_velho_db); _cv.executescript(_s.SCHEMA)
_cv.execute("INSERT INTO photo(id,event_code,bytes,n_faces,criado) VALUES('antiga','OLD',x'00',1,1)"); _cv.commit()
_s.migra(_cv)
_tabs = {r[0] for r in _cv.execute("SELECT name FROM sqlite_master WHERE type='table'")}
checa("migracao cria as tabelas novas num banco antigo", {"medida_foto", "medida_tela"} <= _tabs, True)
checa("migracao nao inventa medida para foto antiga",
      _cv.execute("SELECT COUNT(*) FROM medida_foto").fetchone()[0], 0)
checa("migracao preserva a foto antiga", _cv.execute("SELECT COUNT(*) FROM photo WHERE id='antiga'").fetchone()[0], 1)
_s.migra(_cv)
checa("migracao roda duas vezes sem erro", True, True)

print("\n[41] ADR-0048: ninguem toma evento alheio pelo codigo do QR")
_d48 = C.post("/signup", data={"email": "d48@t.com", "senha": "senha123", "nome": "D48"}).json()["token"]
_i48 = C.post("/signup", data={"email": "i48@t.com", "senha": "senha123", "nome": "Intrusa"}).json()["token"]
checa("dona cria o evento", C.post("/event", data={"code": "T48A", "name": "Festa 48"}, headers=h(_d48)).status_code, 200)
_s48 = C.post("/selfie", data={"event": "T48A", "consent": "true", "nome": "Ana", "contato": "11 9"},
              files={"file": ("s.jpg", jpeg(), "image/jpeg")})
_g48 = _s48.json().get("guest_id", "")
checa("outra conta com o mesmo codigo leva 409", C.post("/event", data={"code": "T48A", "name": "Roubado"}, headers=h(_i48)).status_code, 409)
checa("e o evento continua da dona", rig.store.evento("T48A")["dono"], "d48@t.com")
checa("e o nome nao mudou", rig.store.evento("T48A")["nome"], "Festa 48")
checa("a intrusa nao le os contatos", C.get("/contatos?event=T48A", headers=h(_i48)).status_code, 403)
checa("sem sessao nao cria evento", C.post("/event", data={"code": "T48B"}).status_code, 401)
checa("e sem sessao nao deixa o evento da dona orfao", C.post("/event", data={"code": "T48A"}).status_code, 401)
checa("dono intacto depois da tentativa anonima", rig.store.evento("T48A")["dono"], "d48@t.com")
checa("reenvio da propria dona continua 200 (o app tenta ate 8 vezes)",
      C.post("/event", data={"code": "T48A", "name": "Festa 48"}, headers=h(_d48)).status_code, 200)

print("\n[42] ADR-0048: encerrar FECHA a porta para convidado novo, e da para reabrir")
_st = C.get("/stats?event=T48A").json()
checa("/stats traz o nome do evento para o convidado", _st.get("nome"), "Festa 48")
checa("/stats diz que esta aberto", _st.get("status"), "live")
checa("/stats diz se pede contato (padrao: pede)", _st.get("pede_contato"), True)
checa("dona encerra", C.post("/event/close", data={"code": "T48A"}, headers=h(_d48)).status_code, 200)
checa("/stats diz encerrado", C.get("/stats?event=T48A").json().get("status"), "done")
checa("convidado NOVO leva 410", C.post("/selfie", data={"event": "T48A", "consent": "true"},
      files={"file": ("s.jpg", jpeg(), "image/jpeg")}).status_code, 410)
checa("quem ja entrou continua com o feed", C.get(f"/feed?event=T48A&guest_id={_g48}").status_code, 200)
_r48 = C.post("/ingest", data={"event": "T48A"}, files={"file": ("tarde.jpg", jpeg(), "image/jpeg")}, headers=h(_d48))
checa("a dona ainda envia as fotos que sobraram", _r48.status_code, 200)
checa("e elas chegam para quem ja estava dentro", _g48 in (_r48.json().get("matched_guests") or []), True)
checa("reenviar o /event nao reabre em silencio",
      (C.post("/event", data={"code": "T48A", "name": "Festa 48"}, headers=h(_d48)).status_code, rig.store.evento("T48A")["status"]), (200, "done"))
checa("outra conta nao reabre", C.post("/event/reopen", data={"code": "T48A"}, headers=h(_i48)).status_code, 403)
checa("anonimo nao reabre", C.post("/event/reopen", data={"code": "T48A"}).status_code, 401)
checa("a dona reabre", C.post("/event/reopen", data={"code": "T48A"}, headers=h(_d48)).status_code, 200)
checa("e o convidado novo volta a entrar", C.post("/selfie", data={"event": "T48A", "consent": "true"},
      files={"file": ("s.jpg", jpeg(), "image/jpeg")}).status_code, 200)
checa("reabrir evento que nao existe: 404", C.post("/event/reopen", data={"code": "NAOHA48"}, headers=h(_d48)).status_code, 404)
checa("evento criado SEM pedir contato", C.post("/event", data={"code": "T48C", "pede_contato": "0"}, headers=h(_d48)).status_code, 200)
checa("/stats diz que nao pede contato", C.get("/stats?event=T48C").json().get("pede_contato"), False)

print("\n[43] ADR-0048: arquivo incompleto ou corrompido e 422 (o app tira da fila), nunca 500")
_inteira = io.BytesIO(); Image.new("RGB", (900, 900), (120, 60, 30)).save(_inteira, "JPEG", quality=95)
_cortada = _inteira.getvalue()[: len(_inteira.getvalue()) // 3]
_C2 = TestClient(rig.app, raise_server_exceptions=False)
_n_antes = len(rig.store.fotos_de("T48A"))
_rc = _C2.post("/ingest", data={"event": "T48A"}, files={"file": ("IMG_0001.JPG", _cortada, "image/jpeg")}, headers=h(_d48))
checa("JPEG cortado no meio: 422", _rc.status_code, 422)
checa("e a mensagem diz o que houve", "incompleto" in _rc.json().get("detail", ""), True)
_rl = _C2.post("/ingest", data={"event": "T48A"}, files={"file": ("x.jpg", b"\xff\xd8\xff" + b"lixo" * 400, "image/jpeg")}, headers=h(_d48))
checa("lixo com cabecalho de JPEG: 422", _rl.status_code, 422)
checa("nenhuma foto quebrada entrou no evento", len(rig.store.fotos_de("T48A")), _n_antes)
checa("foto inteira continua 200", _C2.post("/ingest", data={"event": "T48A"},
      files={"file": ("ok.jpg", _inteira.getvalue(), "image/jpeg")}, headers=h(_d48)).status_code, 200)
_v48 = os.path.join(tempfile.mkdtemp(), "antigo48.db")
_c48 = _sqlite3.connect(_v48); _c48.executescript(_s.SCHEMA)
_c48.execute("INSERT INTO event(code,dono,nome) VALUES('VELHO','x@t.com','Antigo')"); _c48.commit()
_s.migra(_c48)
checa("evento antigo ganha pede_contato=1 (continua pedindo, como antes)",
      _c48.execute("SELECT pede_contato FROM event WHERE code='VELHO'").fetchone()[0], 1)

print("\n" + ("TODOS OS TESTES PASSARAM" if not FALHAS else f"{len(FALHAS)} FALHA(S): {FALHAS}"))
sys.exit(1 if FALHAS else 0)
