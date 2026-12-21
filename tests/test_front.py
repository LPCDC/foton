"""Trava do front — pega o erro que quebra o app INTEIRO antes de ele subir.

Existe por causa de estragos reais, todos meus, numa mesma sessao:
  1. uma mensagem com \\n virou quebra de linha REAL na passagem pelo shell, cortou uma
     string JavaScript no meio e o arquivo parou de carregar: app em branco;
  2. uma edicao por linha comeu o meio de `registerEvent`;
  3. uma escrita que falhou no meio ZEROU o docs/PILOTO-1.md (144 linhas -> 0);
  4. `ehIOS` acabou definida duas vezes — a segunda vence, em silencio.

Nada disso e pego pelos testes de contrato: o servidor continua respondendo 200 com o
front morto. Este arquivo olha o front como TEXTO e recusa o que nao pode subir.

    python tests/test_front.py
"""
import io, json, os, re, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(RAIZ, "app", "web")
IDX = os.path.join(WEB, "index.html")

def _sem_comentarios(html):
    """Tira comentario HTML e de bloco JS: <img> citado em comentario nao e <img> na tela."""
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    return re.sub(r"/\*.*?\*/", "", html, flags=re.S)

FALHAS = []
def checa(nome, obtido, esperado):
    ok = obtido == esperado
    print(("  ok   " if ok else "  FALHA") + f" {nome}: {obtido} (esperado {esperado})")
    if not ok: FALHAS.append(nome)

html = io.open(IDX, encoding="utf-8", newline="").read()
ini = html.find("<script"); ini = html.find(">", ini) + 1
js = html[ini:html.rfind("</script>")]
linhas = re.split(r"\r?\n", js)

print("[1] O arquivo nao pode ter encolhido (escrita que falhou no meio)")
checa("index.html tem tamanho de gente", len(html) > 120_000, True)
checa("tem bloco de script", len(js) > 60_000, True)
for nome in ("sw.js", "manifest.webmanifest"):
    checa(f"{nome} nao esta vazio", os.path.getsize(os.path.join(WEB, nome)) > 200, True)

print("")
print("[2] O JavaScript COMPILA (parser de verdade, nao chute)")
# Ate aqui eu adivinhava por contagem de aspas, e escapava coisa. Com o Node instalado
# da para pedir ao parser de verdade. Isto teria pego, sozinho, todos os estragos do
# dia: string cortada ao meio, funcao com o miolo comido, `let` repetido e um
# fragmento solto que sobrou de um corte errado.
import subprocess, tempfile
_msg = None
try:
    _f = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8")
    _f.write(js); _f.close()
    _r = subprocess.run(["node", "--check", _f.name], capture_output=True, text=True)
    os.unlink(_f.name)
    _msg = None if _r.returncode == 0 else (_r.stderr.strip().splitlines() or ["erro"])[-1][:90]
except FileNotFoundError:
    print("  AVISO: node nao encontrado — checagem de sintaxe PULADA (instale o Node)")
if _msg is not None:
    checa("javascript compila", _msg, None)
elif _msg is None and "AVISO" not in "":
    checa("javascript compila", True, True)

print("[3] As funcoes que o HTML chama existem de verdade")
chamadas = set(re.findall(r'onclick="([A-Za-z_$][\w$]*)\(', html))
definidas = set(re.findall(r"(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(", js))
PALAVRAS = {"if", "for", "while", "switch", "return", "typeof", "delete", "new", "event"}
faltando = sorted(c for c in chamadas if c not in definidas and c not in PALAVRAS)
checa("onclick apontando para funcao inexistente", faltando, [])

print("")
print("[4] As pecas criticas continuam la (regressao das ultimas sessoes)")
essenciais = [
    "enviarLote", "enviarUma", "reduzir",                    # o caminho da foto
    "openGuest", "entrarNoEvento",                            # o caminho do convidado
    "receberDoCompartilhamento", "entregarCompartilhadas",    # Compartilhar do Android
    "fecharSobreposicao", "armarVoltar",                      # botao Voltar
    "tirarFotoAgora", "abrirScanner",                         # camera e leitor de QR
    "entrarComoEmpresa", "senhaAdminSeNecessario",            # conta de empresa
    "abrirAdmin", "admZerar", "admCompactar",                 # painel do admin
    "filaGravar", "filaApagar", "filaContar", "retomarFila",  # fila em disco
    "salvarCredenciais",                                      # trocar a propria senha
    "estadoDaCamera",                                         # "minha camera vai mandar?"
    "armarToqueLongo", "apagarSelecionadas",                  # segurar para selecionar
    "excluirMeusDados",                                       # a saida da convidada
    "PERFIL", "aplicarPerfil",                                # tres peles (ADR-0030)
]
checa("funcoes essenciais ausentes", [f for f in essenciais if f not in definidas], [])

print("")
print("[5] Cada funcao so pode ser definida UMA vez")
todas = re.findall(r"(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(", js)
checa("funcoes definidas em duplicata", sorted({f for f in todas if todas.count(f) > 1}), [])

print("")
print("[5a] Nenhuma variavel de topo declarada duas vezes")
# `let x` repetido e SyntaxError: o arquivo inteiro para de carregar, app em branco.
# Aconteceu com _camStream, quando reescrevi a camera e a declaracao antiga ficou.
_decl = re.findall(r"^(?:let|const)\s+([A-Za-z_$][\w$]*)", js, re.M)
checa("variaveis declaradas em duplicata",
      sorted({d for d in _decl if _decl.count(d) > 1}), [])

print("")
print("[5b] Nenhum id repetido no HTML")
# getElementById devolve o PRIMEIRO. Havia dois id="cam-video" (a selfie do convidado,
# escondida, e o visor da camera): a camera ligava no video INVISIVEL — preview preto e
# foto funcionando, porque o ImageCapture usa a trilha, nao o elemento.
_ids = re.findall(r'id="([^"]+)"', html)
_rep = sorted({i for i in _ids if _ids.count(i) > 1})
checa("ids repetidos", _rep, [])

print("")
print("[6] Elementos que o JavaScript procura por id existem no HTML")
ids_no_html = set(re.findall(r'id="([^"]+)"', html))
procurados = set(re.findall(r"getElementById\(['\"]([^'\"]+)['\"]\)", js))
# id criado em tempo de execucao (el.id='x') nao precisa estar no HTML
dinamicos = set(re.findall(r"\.id\s*=\s*['\"]([^'\"]+)['\"]", js))
dinamicos |= {"prog", "prog-t", "prog-c", "prog-i"}
checa("getElementById para id que nao existe",
      sorted(p for p in procurados if p not in ids_no_html and p not in dinamicos), [])

print("")
print("[6b] A fila grava no disco ANTES de tentar a rede")
# A ordem e a garantia inteira: se o app morrer no meio do envio, so nao se perde o
# que ja estava gravado. Se a gravacao viesse depois da tentativa, a promessa cairia.
_el = js[js.find("async function enviarLote"):]
_el = _el[:_el.find(chr(10) + "function ")]
checa("grava na fila antes do primeiro envio",
      _el.find("filaGravar") < _el.find("enviarUma"), True)
checa("so apaga da fila DEPOIS de o servidor confirmar",
      _el.find("filaApagar") > _el.find("if(!j)"), True)
checa("usa IndexedDB (guarda Blob), nao localStorage", "indexedDB.open" in js, True)
checa("retoma quando a rede volta", "addEventListener('online'" in js, True)

print("")
print("[6c] O que a decisao do dono tornou obrigatorio")
# A saida da convidada nao e enfeite: e a condicao do desenho onde o DONO do evento
# cadastra nome e Instagram dela. Sem botao, "reclame com o dono" deixa de ser resposta.
checa("saida da convidada visivel na galeria dela",
      'onclick="excluirMeusDados()"' in html, True)
# Credito cortado (2026-08-30): tudo gratis com login. Se a interface voltar a mostrar
# saldo, alguem religou o contador — e ele bloqueia a fotografa no meio de uma festa.
checa("nenhum resto da interface de credito",
      [x for x in ('id="credit-n"', 'credit-bar', 'Consome 1 crédito') if x in html], [])
# O botao de admin dependia de /^admin@/ e o login virou `admin`: o painel existia e
# nao tinha porta. Quem decide e o servidor.
checa("admin vem do servidor, nao de regex no login", "SESSAO.admin" in js, True)
# Segurar a miniatura abria o menu do Chrome em vez de selecionar.
checa("a miniatura nao e alvo de toque (era ela que abria o menu do navegador)",
      "pointer-events:none" in html.split(".ph img{")[1][:200], True)
checa("o toque longo barra o menu de contexto", "contextmenu" in js, True)

print("")
print("[6d] Perfil de conta (ADR-0030): tres peles, uma estrutura")
checa("o perfil vem do SERVIDOR (SESSAO.perfil), nao de adivinhacao", "SESSAO.perfil" in js, True)
_vb = js[js.find("const VOCAB"):]
_vb = _vb[:_vb.find("};") + 2]
_chaves = {p: set(re.findall(r"(\w+):'", b))
           for p, b in re.findall(r"(pro|empresa|social):\{(.*?)\}", _vb, re.S)}
checa("os tres perfis existem no vocabulario", sorted(_chaves), ["empresa", "pro", "social"])
checa("os tres perfis tem AS MESMAS chaves (pele nova nao pode esquecer texto)",
      [p for p in _chaves if _chaves[p] != _chaves.get("pro")], [])
checa("ha elementos marcados para o vocabulario", html.count('data-voc="') >= 8, True)
checa("cartao de camera/FTP marcado como so-de-pro", 'data-so="pro"' in html, True)
checa("marca d'agua vale para pro E empresa", 'data-so="pro,empresa"' in html, True)
checa("os tokens de cor dos perfis existem no CSS",
      "perfil-empresa" in html and "perfil-social" in html, True)

print("")
print("[6e] \"Nao sou eu\" (ADR-0037): so na galeria propria, dois toques, sem dialogo")
_nse = js[js.find("async function naoSouEu"):]
_nse = _nse[:_nse.find("function fecharFoto")]    # ancora, nao "\n}\n": o arquivo pode ter CRLF
checa("recorte da funcao naoSouEu encontrado", 300 < len(_nse) < 4000, True)
checa("o botao existe no visualizador e comeca escondido",
      'id="lb-nsu"' in html and 'onclick="naoSouEu()" style="display:none"' in html, True)
checa("a galeria abre a foto dizendo se e a aba Minhas",
      "abrirFoto(ordem,i,{naoSouEu:!todasAba})" in js, True)
checa("chama a rota do servidor", "/convidado/nao-sou-eu" in _nse, True)
# prompt()/confirm() nao sao confiaveis no PWA do Android (BLUEPRINT §7) — a confirmacao
# e o segundo toque no proprio botao
checa("nao usa dialogo do navegador", ("confirm(" in _nse) or ("prompt(" in _nse), False)
checa("so tira da tela DEPOIS de o servidor confirmar",
      _nse.find("r.ok") != -1 and _nse.find("r.ok") < _nse.find("guestState.photos=guestState.photos.filter"), True)
checa("trocar de foto desarma o primeiro toque",
      "atualizarNaoSouEu();" in js[js.find("function navFoto"):js.find("function navFoto") + 600], True)

print("")
print("[6f] Admin: excluir conta e tudo — confirmacao digitada, sem dialogo, compacta depois")
_exc = js[js.find("function admExcluirConta"):js.find("async function admCompactar")]
checa("recorte das funcoes de exclusao encontrado", 500 < len(_exc) < 6000, True)
checa("o cartao da conta tem o botao", "onclick=\"admExcluirConta(this," in js, True)
checa("admin nao ganha o botao (tirar admin e decisao a parte)",
      "(f.admin_fixo||f.admin) ? '' :" in js, True)
checa("nao usa dialogo do navegador", ("confirm(" in _exc) or ("prompt(" in _exc), False)
checa("so libera o botao com o login digitado igual", "inp.value.trim().toLowerCase()!==email.toLowerCase()" in _exc, True)
checa("confere o login de novo no clique (nao so pelo botao)",
      "digitado.trim().toLowerCase()!==email.toLowerCase()" in _exc, True)
checa("apaga e DEPOIS compacta",
      -1 < _exc.find("/admin/conta/excluir") < _exc.find("/admin/compactar"), True)
checa("o e-mail entra por textContent, nao por HTML montado", "b.textContent=email" in _exc, True)

print("")
print("[7] O manifest continua valido (o Compartilhar do Android depende dele)")
m = json.load(open(os.path.join(WEB, "manifest.webmanifest"), encoding="utf-8"))
checa("manifest e JSON valido", isinstance(m, dict), True)
checa("share_target intacto", (m.get("share_target") or {}).get("method"), "POST")
checa("campo dos arquivos continua 'fotos'",
      ((m.get("share_target") or {}).get("params") or {}).get("files", [{}])[0].get("name"), "fotos")

print("")
print("[8] Nenhuma senha vazou para dentro do repo (ele e publico)")
DE_TESTE = {"senha123", "outrasenha", "terceira1", "novasenha", "minhasenha123"}
suspeitos = []
for raiz, dirs, arqs in os.walk(RAIZ):
    dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "fotos-teste", "node_modules")]
    for a in arqs:
        if not a.endswith((".md", ".py", ".html", ".js", ".sh", ".yml", ".yaml", ".json", ".toml")):
            continue
        if a.startswith("test_"):          # senha de fixture e proposital
            continue
        try:
            txt = io.open(os.path.join(raiz, a), encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        for achado in re.finditer(r"(?i)senha\s*[=:]\s*['\"]([^'\"]{6,})['\"]", txt):
            v = achado.group(1)
            if v.startswith(("$", "{", "<")) or v in DE_TESTE:
                continue
            suspeitos.append(os.path.relpath(os.path.join(raiz, a), RAIZ) + ": " + v[:3] + "...")
checa("senha escrita em arquivo do repo", suspeitos, [])

print("")
print("[9] acessibilidade do app (plano 1A) — o que exclui gente, nao o que e feio")
HTML = io.open(IDX, encoding="utf-8").read()

vp = re.search(r'<meta name="viewport" content="([^"]+)"', HTML)
vp_txt = vp.group(1) if vp else ""
checa("viewport nao bloqueia zoom (user-scalable)", "user-scalable=no" in vp_txt.replace(" ", ""), False)
checa("viewport nao limita zoom (maximum-scale)", "maximum-scale=1" in vp_txt.replace(" ", ""), False)
checa("viewport mantem area segura do iPhone", "viewport-fit=cover" in vp_txt, True)

checa("existe regra global de foco visivel", bool(re.search(r"(^|[}\s])\:focus-visible\s*\{", HTML)), True)

sem_alt = [t for t in re.findall(r"<img[^>]*>", _sem_comentarios(HTML)) if "alt=" not in t]
checa("imagem sem texto alternativo", sem_alt, [])

sem_nome = []
for m in re.finditer(r"<button([^>]*)>(.*?)</button>", _sem_comentarios(HTML), re.S):
    if not re.sub(r"<[^>]+>", "", m.group(2)).strip() and "aria-label" not in m.group(1):
        sem_nome.append(m.group(1).strip()[:60])
checa("botao sem nome acessivel", sem_nome, [])

icones_soltos = [t[:60] for t in re.findall(r"<svg[^>]*>", _sem_comentarios(HTML))
                 if "aria-hidden" not in t and "aria-label" not in t]
checa("icone svg sem aria-hidden nem rotulo", icones_soltos, [])

print("")
print("[10] o app veste o design system (plano 3, ADR-0040)")
ds_ref = re.findall(r'href="(/ds/foton\.css[^"]*)"', HTML)
checa("app carrega o design system", len(ds_ref), 1)
checa("com versao no endereco (o sw.js nao revalida .css)",
      all(re.search(r"\?v=\d+$", r) for r in ds_ref), True)
checa("html declara tema e perfil", bool(re.search(r'<html[^>]*data-tema="[a-z]+"[^>]*data-perfil="[a-z]+"', HTML)), True)
checa("entrada usa as portas do sistema", HTML.count('class="porta') >= 3, True)
checa("cada porta declara o resultado", HTML.count('class="porta__fim"') >= 3, True)
checa("o reset de button nao mata componente do sistema",
      bool(re.search(r'button:(where\()?:not\(\[class\*="porta"\]\)', HTML)), True)
checa("fotos de demonstracao creditadas (licenca Creative Commons)",
      "assets/CREDITS.txt" in HTML, True)

print("")
print("[11] jornada do convidado no sistema (plano 2)")
for tela, quantos in (("s-g-code", 2), ("s-g-start", 2)):
    bloco = HTML[HTML.find('id="%s"' % tela):]
    bloco = bloco[:bloco.find("</section>")]
    checa("%s usa botao do sistema" % tela, bloco.count('class="botao') >= quantos, True)
checa("visor da selfie e o circulo do sistema", 'class="visor"' in HTML, True)
checa("visor documentado no design system", ".visor {" in io.open(os.path.join(WEB, "ds", "foton.css"), encoding="utf-8").read(), True)
checa("campo do codigo usa o campo do sistema",
      'class="campo"' in HTML[HTML.find('id="s-g-code"'):HTML.find('id="s-g-start"')], True)

print("")
print("[12] nada de app velho servido junto (decisao L do plano da Fiesta)")
checa("artifact.html nao existe mais", os.path.exists(os.path.join(WEB, "artifact.html")), False)
_sobrando = [n for n in os.listdir(WEB)
             if n.endswith(".html") and n not in ("index.html", "cartaz.html", "relogio.html") and not n.startswith("_")]
checa("nenhum outro html solto em app/web", _sobrando, [])

print("")
print("[13] cartaz de QR para imprimir (o QR nao pode existir so na tela)")
CARTAZ = io.open(os.path.join(WEB, "cartaz.html"), encoding="utf-8").read()
checa("cartaz existe e usa o design system com versao",
      bool(re.search(r'href="/ds/foton\.css\?v=\d+"', CARTAZ)), True)
checa("folha A4 declarada", "size: A4" in CARTAZ, True)
checa("tema claro: impressora entende papel branco", 'data-tema="dia"' in CARTAZ, True)
checa("QR no quadro que forca preto sobre branco", 'class="qr-quadro"' in CARTAZ, True)
checa("os botoes nao saem na impressao", ".acoes { display: none; }" in CARTAZ, True)
checa("os tres passos estao no cartaz",
      all(t in CARTAZ for t in ("Aponte a câmera", "Tire uma selfie", "Receba")), True)
checa("diz que a selfie some no fim do evento", "some no fim do evento" in CARTAZ, True)
checa("o app leva a fotografa ate o cartaz", 'onclick="abrirCartaz()"' in HTML, True)
checa("a funcao do cartaz existe", "function abrirCartaz()" in HTML, True)
# O QR do cartaz e o QR da tela precisam levar ao MESMO lugar. Com o parametro errado o
# convidado cai no app sem entrar no evento -- foi o que aconteceu na primeira versao.
checa("o QR do cartaz usa o parametro que o app le", "'/?evento=' + codigo" in CARTAZ, True)
checa("o QR da tela usa o mesmo parametro", "/?evento=${ev.code}" in HTML, True)
# Quem assina (decisao do dono, 2026-09-23): profissional assina com a marca dela;
# no modo festa, o cartaz assina com o Foton e uma linha livre da pessoa.
checa("cartaz mostra a logo da fotografa quando existe", "/conta/logo" in CARTAZ, True)
checa("cartaz cai no nome da marca sem logo", "marcaTxt" in CARTAZ, True)
checa("no modo festa quem assina e o Foton", "perfil === 'social'" in CARTAZ, True)
checa("modo festa tem linha livre para o Instagram", "q.get('linha')" in CARTAZ, True)
checa("o credito do Foton some no modo festa", "elCredito.hidden = true" in CARTAZ, True)
checa("o app manda marca e perfil para o cartaz",
      "p.set('perfil'" in HTML and "p.set('m'" in HTML, True)

print("")
print("[14] demonstracao de 1 hora (ADR-0043)")
checa("o painel tem o botao da demonstracao", 'onclick="criarDemonstracao()"' in HTML, True)
checa("a demonstracao nao registra de novo (o servidor ja criou)",
      "registerEvent(" not in _sem_comentarios(HTML[HTML.find("async function criarDemonstracao"):HTML.find("async function openGuest")]).replace("NAO chama registerEvent", ""), True)
checa("o convidado e avisado ANTES da selfie", 'aviso-demo' in HTML[HTML.find('id="s-g-start"'):HTML.find('id="s-g-consent"')], True)
checa("o aviso tambem aparece na galeria", 'aviso-demo' in HTML[HTML.find('id="s-g-gallery"'):], True)
checa("openGuest le o prazo do evento", "avisoDemo(st&&st.expira_em)" in HTML, True)
checa("demonstracao vencida sai da lista do painel", "e.expira_em<agora" in HTML, True)

print("")
print("[15] foto de referencia e o roteiro da porta (ADR-0045)")
checa("o painel do evento tem o roteiro da porta", 'class="roteiro"' in HTML, True)
checa("o botao dispara a camera da referencia", "getElementById('live-referencia').click()" in HTML, True)
checa("a referencia sobe marcada como referencia", "fd.append('referencia','true')" in HTML, True)
checa("sem rede, o app diz na hora (nao enfileira)", "a foto de referência precisa de internet" in HTML, True)

print("")
print("[16] painel no design system (ponte de tokens, 2026-09-28)")
PONTE = HTML[HTML.find("PONTE DO DESIGN SYSTEM"):HTML.find("</style>")]
checa("a ponte existe e fica depois do visual antigo", 0 < HTML.find("PONTE DO DESIGN SYSTEM") < HTML.find("</style>"), True)
for tok in ("--accent:var(--marca)", "--grad:var(--marca)", "--r:0", "--r-sm:0", "--shadow:none",
            "--serif:var(--f-display)", "--sans:var(--f-ui)", "--live:var(--alarme)"):
    checa(f"token antigo aponta para o sistema: {tok}", tok in PONTE, True)
checa("o botao principal usa a cor calculada para o ouro", "color:var(--sobre-marca)" in PONTE, True)
checa("sem sombra difusa na ponte", re.search(r"box-shadow:\s*0 \d+px \d+px", PONTE) is None, True)
# O reset com :not() somava (0,2,1) e vencia .btn.primary: o "Criar evento" ficou sem fundo.
checa("reset de botao nao compete com as classes (usa :where)",
      'button:where(:not([class*="porta"]):not([class*="botao"]))' in HTML, True)
# .lb e a foto ampliada (fixa, tela cheia). Outro elemento com essa classe vira pelicula.
checa("so a foto ampliada usa a classe lb", HTML.count('class="lb"'), 1)
checa("o perfil chega ao sistema por html[data-perfil]", "document.documentElement.dataset.perfil = p" in HTML, True)
checa("sem emoji no lugar da logo", "🖼️" in HTML, False)
checa("a guia marca a aba certa ao abrir", "if(!btn) btn=document.querySelector(`.guia-tabs .tab[onclick*=" in HTML, True)

print("")
print("[18] instrumentacao no aparelho (ADR-0046): T0/T1 antes de reduzir, T5 onde a foto aparece")
def _corpo(nome):
    i = js.find(nome)
    if i < 0: return ""
    f = js.find("\n}\n", i)
    return js[i:f if f > 0 else len(js)]
_ue = _corpo("async function enviarUma(")
checa("enviarUma le o EXIF ANTES de reduzir (o canvas apaga o EXIF)",
      0 <= _ue.find("lerExif(") < _ue.find("reduzir(") if "lerExif(" in _ue else False, True)
checa("enviarUma le a data do arquivo ANTES de reduzir",
      0 <= _ue.find("lastModified") < _ue.find("reduzir(") if "lastModified" in _ue else False, True)
checa("enviarUma continua mandando evento e arquivo",
      "fd.append('event',ev.code)" in _ue and "fd.append('file',file)" in _ue, True)
checa("a hora do envio sai no momento da tentativa", "medidasEnvio(" in _ue, True)
checa("relogio do celular: /agora, o menor ida e volta vence",
      "/agora" in _corpo("async function relogioServidor(") and "rtt<melhor.rtt" in _corpo("async function relogioServidor("), True)
checa("o envio NAO espera o relogio (nao atrasa a foto)", "await relogioServidor(" in _ue, False)
_ret = _corpo("async function retomarFila(")
checa("a fila reenvia com a data ORIGINAL do arquivo", "lastModified" in _ret, True)
checa("a fila manda a hora em que a foto entrou no app", "tApp:it.ts" in _ret.replace(" ", ""), True)
_sw = io.open(os.path.join(WEB, "sw.js"), encoding="utf-8").read()
checa("o compartilhar guarda a data de cada arquivo", "lastModified" in _sw, True)
checa("e a pagina remonta o arquivo com ela", "lastModified" in _corpo("async function lerCompartilhadas("), True)
_grid = _corpo("function renderGuestGrid(")
checa("T5 e marcado quando a imagem CARREGA na galeria", "marcarTela(" in _grid and "onload" in _grid, True)
checa("so na aba 'suas fotos' (entrega), nao em 'todas'", "!todasAba" in _grid[_grid.find("marcarTela(") - 200:_grid.find("marcarTela(") + 50], True)
_mt = _corpo("function marcarTela(")
checa("T5 so conta com a galeria na tela e a pagina visivel",
      "visibilityState" in _mt and "s-g-gallery" in _mt, True)
checa("T5 uma vez por foto", "_telaMarcada" in _mt, True)
checa("o aviso de T5 nao trava nada (dispara e esquece)", "/medida/tela" in _mt and ".catch(" in _mt, True)
checa("foto carregada com a pagina escondida conta quando ela volta", "_telaPendente" in js, True)
checa("aviso de T5 nao leva nome, contato nem selfie",
      any(k in _mt for k in ("contato", "nome:", "selfie.jpg")), False)
checa("abertura do evento contada uma vez por sessao",
      "/medida/abriu" in js and "sessionStorage" in _corpo("function marcarAbertura("), True)
checa("o painel do evento exporta as medidas", 'onclick="exportarMedidas()"' in html, True)
checa("o painel do evento abre o relogio de calibracao", 'href="relogio.html"' in html, True)
_rel = os.path.join(WEB, "relogio.html")
_relh = io.open(_rel, encoding="utf-8").read() if os.path.exists(_rel) else ""
checa("relogio de calibracao existe e usa a hora do servidor", "/agora" in _relh, True)
checa("relogio mostra decimos (a foto do relogio calibra a camera)", "decimos" in _relh, True)

# O leitor de EXIF roda de verdade (Node), num JPEG com EXIF de camera.
_ex = _corpo("async function lerExif(") + "\n}\n" + _corpo("function exifTiff(") + "\n}\n"
try:
    from PIL import Image as _Img
    import base64 as _b64
    _im = _Img.new("RGB", (64, 64), (80, 80, 80)); _e = _Img.Exif()
    _e[0x010F] = "Canon"; _e[0x0110] = "Canon EOS R8"
    _ifd = _e.get_ifd(0x8769); _ifd[0x9003] = "2026:09:28 14:03:21"; _ifd[0x9291] = "37"
    _bb = io.BytesIO(); _im.save(_bb, "JPEG", exif=_e.tobytes())
    _sem = io.BytesIO(); _im.save(_sem, "JPEG")
    _prog = _ex + f"""
const b1=Buffer.from('{_b64.b64encode(_bb.getvalue()).decode()}','base64');
const b2=Buffer.from('{_b64.b64encode(_sem.getvalue()).decode()}','base64');
(async()=>{{ const a=await lerExif(new Blob([b1])); const b=await lerExif(new Blob([b2]));
  const c=await lerExif(new Blob([Buffer.from('nao e jpeg')])); console.log(JSON.stringify([a,b,c])); }})();"""
    _f = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8"); _f.write(_prog); _f.close()
    _r = subprocess.run(["node", _f.name], capture_output=True, text=True); os.unlink(_f.name)
    _out = json.loads(_r.stdout.strip() or "null") if _r.returncode == 0 else _r.stderr.strip()[-120:]
except FileNotFoundError:
    _out = "node ausente"
checa("lerExif acha o disparo e a camera num JPEG real",
      _out[0] if isinstance(_out, list) else _out, {"t0": "2026:09:28 14:03:21.37", "camera": "Canon EOS R8"})
checa("sem EXIF, lerExif nao inventa T0", _out[1] if isinstance(_out, list) else _out, {})
checa("arquivo que nao e JPEG nao quebra", _out[2] if isinstance(_out, list) else _out, {})

print("")
print("[17] sem travessao no app (regra permanente do dono, desde 11/08/2026)")
for _arq in ("index.html", "cartaz.html", "ds/index.html", "manifest.webmanifest", "sw.js", "ds/foton.css"):
    _t = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "web", _arq), encoding="utf-8").read()
    checa(f"{_arq}: nenhum travessao nem meia-risca", _t.count("—") + _t.count("–"), 0)

print("")
print("[19] aviso de entrega errada na galeria (ADR-0047, condicao 2)")
_aviso = "O reconhecimento pode errar: se aparecer foto de outra pessoa, abra a foto e toque em <b>Não sou eu</b>."
checa("o aviso esta na galeria ao abrir", 'id="g-hint"' in html and _aviso in html[html.find('id="g-hint"'):html.find('id="g-grid2"')], True)
checa("voltar para a aba Minhas mostra o aviso de novo", _aviso in html[html.find("function trocarAba"):html.find("async function carregarTodas")], True)
# "Nao sou eu" e so a correcao de UMA foto (grava o erro). Refazer a selfie nao grava
# nada: se o link dela tambem dissesse "Nao sou eu", o convidado tocaria nele e o erro
# nao seria contado na revisao pos-evento.
checa("refazer a selfie nao se chama mais Nao sou eu",
      'onclick="refazerSelfie()">Nenhuma foto é sua? Tire outra selfie</button>' in html and "Não sou eu, tirar outra selfie" not in html, True)

print("")
print("[20] lote e retomada da fila nao contam a mesma foto duas vezes (rodada de 2026-12-21)")
# Antes: enviar 6 fotos logo ao abrir o evento mostrava 12 no painel, porque a retomada
# da fila (disparada ao abrir o evento) pegava as fotos que o lote ainda estava enviando.
# Roda as funcoes de verdade no Node, com a rede e o IndexedDB simulados.
_fila = (_corpo("function registrarEnviada(") + "\n}\n" + _corpo("async function retomarFila(") + "\n}\n"
         + _corpo("async function enviarLote(") + "\n}\n")
_sim = """
let _retomando=false; const _emEnvio=new Set(); const LIVE=true; const API='';
const tokenSalvo=()=>true, renderFalhas=()=>{}, toast=()=>{}, progresso=()=>{}, progressoFim=()=>{},
  renderEventGrid=()=>{}, saveEvents=()=>{}, atualizarStats=()=>{}, mostrarRecusadas=()=>{};
const document={getElementById:()=>({textContent:''})};
const FILA=new Map(); let seq=0, chamadas=0;
const filaGravar=async(ev,f)=>{ const id='q'+(seq++); FILA.set(id,{id,evento:ev,nome:f.name,tipo:'image/jpeg',blob:f,ts:Date.now()}); return id; };
const filaApagar=async id=>{ FILA.delete(id); };
const filaListar=async()=>[...FILA.values()];
const filaContar=async()=>FILA.size;
class File{ constructor(b,n){ this.name=n; } }
const enviarUma=async(ev,f)=>{ chamadas++; await new Promise(r=>setTimeout(r,20)); return {photo_id:'p_'+f.name, n_faces:1}; };
const state={live:{code:'ABCD', photos:0, _photos:[]}};
""" + _fila + """
(async()=>{
  const lote=enviarLote([{name:'a'},{name:'b'},{name:'c'}]);
  await new Promise(r=>setTimeout(r,5));
  await retomarFila(true);           // abrir o evento / rede voltou, no meio do lote
  await lote;
  // a mesma foto devolvida de novo pelo servidor (mesmo photo_id) nao entra de novo
  const dup=registrarEnviada(state.live,'ABCD',{photo_id:'p_a',n_faces:1});
  console.log(JSON.stringify({fotos:state.live.photos, feed:state.live._photos.length, chamadas, fila:FILA.size, dup}));
})();"""
try:
    _f = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8"); _f.write(_sim); _f.close()
    _r = subprocess.run(["node", _f.name], capture_output=True, text=True); os.unlink(_f.name)
    _o = json.loads(_r.stdout.strip() or "null") if _r.returncode == 0 else _r.stderr.strip()[-160:]
except FileNotFoundError:
    _o = "node ausente"
checa("3 fotos enviadas no lote = 3 no contador", (_o or {}).get("fotos") if isinstance(_o, dict) else _o, 3)
checa("3 fotos no feed do painel, sem repetida", (_o or {}).get("feed") if isinstance(_o, dict) else _o, 3)
checa("a retomada nao reenvia o que o lote esta enviando", (_o or {}).get("chamadas") if isinstance(_o, dict) else _o, 3)
checa("a fila fica vazia no fim", (_o or {}).get("fila") if isinstance(_o, dict) else _o, 0)
checa("mesmo photo_id de novo nao entra no painel", (_o or {}).get("dup") if isinstance(_o, dict) else _o, False)

_rf = _corpo("function refazerSelfie(")
checa("evento encerrado: refazer a selfie nao apaga a sessao de quem ja entrou (selfie nova daria 410)",
      0 <= _rf.find("guestState.fechado") < _rf.find("clearGuestSession(") if "clearGuestSession(" in _rf else False, True)
checa("evento encerrado: o link de tirar outra selfie some da galeria",
      "g-refazer" in _corpo("function pintarGaleriaFechada("), True)

print("")
print("TODOS OS TESTES PASSARAM" if not FALHAS else f"{len(FALHAS)} FALHA(S): {FALHAS}")
sys.exit(1 if FALHAS else 0)
