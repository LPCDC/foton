# DECISIONS.md — Architecture Decision Records (ADRs)

> Nenhuma decisão arquitetural importante é tomada em silêncio.
> Cada ADR: **Decisão · Contexto · Alternativas · Justificativa · Consequências · Status**.
> Status: `PROPOSED` · `ACCEPTED` · `REJECTED` · `SUPERSEDED` · `OPEN` (aguarda experimento/decisão).

Formato para copiar:

```
## ADR-XXXX — <título curto>
- **Status:** ...
- **Data:** AAAA-MM-DD
- **Decisão:** ...
- **Contexto:** ...
- **Alternativas:** ...
- **Justificativa:** ...
- **Consequências:** ...
```

---

## ADR-0001 — Repositório git dedicado para o projeto
- **Status:** ACCEPTED
- **Data:** 2026-08-23
- **Decisão:** criar um repo git próprio em `C:\Users\Pichau\Menir ClickPal`, isolado do repo da home. **Aprovado pelo dono em 2026-08-23; `git init` executado + `.gitignore` protegendo biometria/segredos/binários.**
- **Contexto:** a pasta **não** é um repo; está aninhada no repo cuja raiz é `C:/Users/Pichau` (home inteira sob versionamento). Commitar aqui poluiria/arriscaria esse repo.
- **Alternativas:** usar o repo da home (rejeitado: escopo errado/risco) · subpasta ignorada (frágil) · repo dedicado (limpo).
- **Justificativa:** isolamento, histórico próprio, `.gitignore` para dados sensíveis/binários.
- **Consequências:** requer `git init` + `.gitignore` (selfies/embeddings/segredos fora do versionamento). **Nada será commitado até aceite.**

## ADR-0006 — Formato do produto: SaaS em nuvem (não edge)
- **Status:** ACCEPTED
- **Data:** 2026-08-23
- **Decisão:** o produto é um **SaaS em nuvem, sem hardware no evento**. Descartado o caminho edge/appliance para o MVP.
- **Contexto:** o cliente-alvo (fotógrafa) não é técnico e exige **turnkey**. Um appliance é um produto de hardware caro de fabricar/suportar. O mercado prova que dá pra ser "na hora" na nuvem (SpotMyPhotos ~2,5s).
- **Alternativas:** appliance turnkey (complexo, hardware) · software no notebook dela (performance/suporte incertos) · **nuvem (mais simples de construir, vender, suportar)**.
- **Justificativa:** simplicidade e velocidade de chegar a produto; equipamento do cliente vira irrelevante.
- **Consequências:** **depende de Internet no local** (mitigado por hotspot 4G/5G). Custo de nuvem por evento entra na economics. Biometria trafega/processa na nuvem → cuidado de privacidade (ADR-0005). Edge/offline vira tier premium **futuro**.

## ADR-0007 — Matching por selfie + reconhecimento facial
- **Status:** ACCEPTED
- **Data:** 2026-08-23
- **Decisão:** o convidado registra **1 selfie**; o sistema casa as fotos por reconhecimento facial e monta o feed pessoal.
- **Contexto:** entregar "na hora" por foto sem capturar dado do convidado a cada clique exige um registro friccionless. Padrão do mercado e do briefing.
- **Alternativas:** entrega direta por foto (exige identificar cada foto manualmente) · galeria geral (sem privacidade).
- **Justificativa:** remove o atrito; escala em festa grande.
- **Consequências:** exige engine facial + índice; biometria sensível (ADR-0005). Precisão/recall viram alvo de benchmark.

## ADR-0008 — Tratamento = watermark + otimização (sem IA de cor no MVP)
- **Status:** ACCEPTED
- **Data:** 2026-08-23
- **Decisão:** o "tratamento na hora" é **watermark + resize/otimização web**. Sem edição automática de cor/exposição no MVP.
- **Contexto:** edição por IA pesa no pipeline e ameaça o P95<10s.
- **Alternativas:** edição por IA (pós-MVP, benchmark) · edição manual do fotógrafo (deixa de ser "na hora").
- **Justificativa:** cabe folgado nos 10s; entrega valor imediato.
- **Consequências:** cor/exposição saem como da câmera. Edição por IA fica no backlog como diferencial futuro.

## ADR-0009 — Reconhecimento facial: self-hosted (YuNet+SFace) para o MVP
- **Status:** SUPERSEDED por ADR-0015 (motor trocado para buffalo_s/SCRFD+ArcFace)
- **Status (histórico):** ACCEPTED (para o MVP) — revisar se aparecer gargalo de precisão em fotos reais
- **Data:** 2026-08-24
- **Decisão:** MVP usa **facial self-hosted** — YuNet (detecção) + SFace (embedding), ONNX/OpenCV, CPU. Sem API gerenciada.
- **Contexto:** EXP-05 mediu **97,2%** no LFW, **~6 ms/rosto** em CPU, **~R$0** de custo, dados sob nosso controle. O critério do dono foi "que fique de uma forma confiável" — self-hosted entrega isso sem enviar rostos a terceiro (melhor p/ LGPD, ADR-0005) e sem custo por chamada.
- **Alternativas:** AWS Rekognition / Azure Face (mais simples, mas custo por chamada, rostos vão a terceiro, dependência externa).
- **Justificativa:** decidido por dado (EXP-05): precisão suficiente, latência desprezível, custo zero, privacidade sob controle.
- **Consequências:** exige hospedar o modelo (37MB) num worker Python. Precisão em **fotos reais de evento** (ângulo/blur/multi-face) ainda é UNKNOWN → EXP futuro com fotos reais pode forçar reavaliação. Comparação com gerenciado fica arquivada como opção de contingência.

## ADR-0010 — Stack do MVP: Netlify + Supabase + Cloudflare R2 + FastAPI
- **Status:** SUPERSEDED por ADR-0014 (infra) e ADR-0016 (app: sem Supabase/R2, monólito FastAPI+SQLite)
- **Status (histórico):** ACCEPTED
- **Data:** 2026-08-24
- **Decisão:** o MVP roda em quatro serviços, todos com free tier:
  - **Netlify (free)** — hospeda o front-end estático (painel da fotógrafa + app do convidado / PWA).
  - **Supabase (free)** — Auth (login/senha), PostgreSQL (usuários, eventos, fotos, embeddings), Realtime (feed ao vivo).
  - **Cloudflare R2** — storage + CDN das fotos (**egress zero**).
  - **FastAPI** num worker Python (Render/Railway) — pipeline: watermark + otimização + YuNet/SFace + match (ADR-0008/0009).
- **Contexto:** o dono perguntou se "Netlify grátis aguenta". Netlify grátis serve **só** front-end estático — não roda OpenCV, não tem banco/auth/storage. O pipeline pesado (modelo 37MB, deps nativas) precisa de um host Python real.
- **Alternativas:** tudo na AWS (mais poderoso, mais caro/complexo, não-turnkey p/ operar) · tudo em serverless (timeout de 10s mata o processamento + cold start do modelo) · Firebase (lock-in, egress caro). Números de free tier pesquisados (2026): Supabase 500MB DB / 1GB storage / 50k MAU / 200 conexões realtime; R2 10GB grátis + egress $0; Render web free 750h/mês (dorme após 15min).
- **Justificativa:** menor stack que cumpre o SLA, com custo ~R$0 no MVP; cada peça é substituível (§4 do CLAUDE.md) e tem free tier real.
- **Consequências:** 4 serviços a orquestrar (runbook em `app/README.md`). Render free dorme após 15min → **cold start ~30-60s**: acordar o worker antes do evento (ping) ou subir p/ plano pago (~US$7/mês) quando houver clientes. Provider trocável sem tocar no front-end (contratos explícitos).

## ADR-0011 — Storage/CDN das fotos: Cloudflare R2 (egress zero)
- **Status:** ACCEPTED
- **Data:** 2026-08-24
- **Decisão:** fotos processadas ficam no **Cloudflare R2**, servidas ao convidado pela CDN do R2.
- **Contexto:** servir foto ao convidado é o item que **mais consome banda** (egress). No S3 o egress é ~US$0,09/GB; no R2 é **US$0** (só paga storage US$0,015/GB/mês). Isso domina a economics por evento.
- **Alternativas:** AWS S3+CloudFront (egress caro) · Supabase Storage (só 1GB free, egress limitado) · Backblaze B2 (bom, mas R2 integra melhor com CDN e egress zero).
- **Justificativa:** egress zero derruba o custo marginal por evento para ~centavos → **viabiliza o one-time payment** (ADR-0012).
- **Consequências:** conta Cloudflare + bucket R2. Front-end aponta pra URL do R2. TTL/expiração das fotos do evento seguem ADR-0005.

## ADR-0012 — Modelo comercial do MVP: pagamento único / créditos por evento
- **Status:** ACCEPTED
- **Data:** 2026-08-24
- **Decisão:** vender **pagamento único** (não assinatura). A fotógrafa compra um **pacote de N eventos** (créditos) e usa quando quiser, sem vencimento mensal. Login/senha dá acesso ao painel; consumir um evento debita um crédito.
- **Contexto:** a primeira cliente (Patrícia) **não quer mensalidade**. O custo marginal por evento é ~R$0 (ADR-0011 + facial self-hosted ADR-0009), então o único custo real é o fixo de hospedagem (baixo) → pagamento único é sustentável.
- **Alternativas:** assinatura mensal (rejeitada pela cliente) · por-foto (atrito de cobrança) · lifetime ilimitado (risco de custo se usar muito — reservado como oferta de early-adopter negociada caso a caso).
- **Justificativa:** casa com o desejo da cliente e com a estrutura de custo (marginal ~zero).
- **Consequências:** preço final aguarda EXP-10 (custo por evento medido). Enquanto isso, a plataforma já implementa **contador de créditos por conta**. Cobrança/checkout de verdade (gateway) fica pós-validação — no MVP os créditos são atribuídos manualmente pelo operador.

## ADR-0005 — Privacidade dos dados biométricos
- **Status:** ACCEPTED
- **Data:** 2026-08-23
- **Decisão:** selfies/rostos/embeddings são **efêmeros**, atados à sessão do evento, descartados ao fim, salvo consentimento explícito. Consentimento no fluxo; sem PII em logs/URLs; QR/sessão com expiração.
- **Contexto:** processamento de biometria **na nuvem** exige cuidado reforçado (LGPD).
- **Alternativas:** retenção por padrão (rejeitado) · biometria sem consentimento (rejeitado).
- **Justificativa:** minimização de dados; confiança do convidado.
- **Consequências:** exige TTL de sessão, expiração de link, política de retenção; se facial for gerenciado, avaliar trânsito/armazenamento dos dados. Base legal final vira ADR ao ser definida com o operador.

---

## ADRs aposentadas pelo pivô para nuvem (2026-08-23)
- **ADR-0002** (CUDA/`nvidia-smi` no Edge Server), **ADR-0003** (toolchain CV local), **ADR-0004** (env Python isolado — agora só do LAB), e o desenho de **entrega híbrida / Cloudflare Tunnel / appliance**: `SUPERSEDED` por **ADR-0006**. A GPU do LAB permanece relevante só para medir o facial self-hosted (EXP-05).

## ADR-0013 — Nome/marca do produto: "Fóton" (tagline "fotos na hora")
- **Status:** ACCEPTED — **pendente clearance final** (INPI + domínio + @Instagram)
- **Data:** 2026-08-24
- **Decisão:** a marca é **Fóton**; "fotos na hora" vira **tagline** descritiva. Logo = o próprio fóton (ponto de luz + lampejo), **sem ícone de câmera**.
- **Contexto:** "Foto na Hora" é termo **genérico/descritivo**, amplamente usado no mercado BR (Fuzuê Fotos na Hora, "foto impressa na hora", Media Pix, etc.) → não registrável no INPI, domínio/Instagram saturados, invisível na busca.
- **Alternativas:** Faísca, Lampejo, Confete (todas apresentadas). Dono escolheu **Fóton** — premium, moderno, raiz "foto" (fóton = partícula de luz), *ownable*.
- **Justificativa:** marca distintiva e protegível; separa **marca** (Fóton) de **categoria** (fotos na hora).
- **Consequências:** antes de investir pesado, **clearance obrigatório**: busca INPI + registrar domínio (ex.: foton.com.br / getfoton) + @ no Instagram. Propagar o nome nos docs/README (ainda citam "Foto na Hora"). Watermark e UI já atualizados.

## Decisões resolvidas (2026-08-24) — histórico, ver ADR-0015/0016 para o que roda hoje
Provider de nuvem, linguagem do backend, storage/CDN e feed ao vivo saíram de "adiadas" e viraram ADR-0010/0011: **Supabase + Netlify + Cloudflare R2 + FastAPI (Python)**, feed via **Supabase Realtime**. Match = brute-force cosine (EXP-06), sem índice dedicado nessa escala. **Esse desenho foi abandonado na prática** — produção roda o monólito da ADR-0016.

## Estado real de hoje (2026-08-28) — ver `BLUEPRINT.md` para o quadro completo
Motor facial: **buffalo_s/SCRFD+ArcFace** (ADR-0015). Stack: **FastAPI + SQLite, um processo só** (ADR-0016). Infra: **Oracle VM própria** (ADR-0014). Domínio: **duckdns + foton.app.br em paralelo** (ADR-0017, em propagação). Modelo comercial: **créditos, pagamento único** (ADR-0012, segue válido — mas ver `BLUEPRINT.md` §10, a própria cliente propôs recorrência, decisão do dono em aberto).

## Ainda adiado (aguarda dado ou decisão)
Preço final (aguarda EXP-10, custo por evento real) · gateway de pagamento (pós-validação) · modelo de recorrência vs. pagamento único (proposta da cliente, ver BLUEPRINT §10) · edge/offline, NFC, edição por IA, estilos artísticos de renderização (pós-piloto — ver `docs/PILOTO-1.md`).

## ADR-0014 — Infraestrutura própria: Oracle Cloud Always Free (São Paulo)
- **Status:** ACCEPTED — em uso
- **Data:** 2026-08-28
- **Decisão:** o Fóton passa a rodar em **VM própria na Oracle Cloud Always Free**, região **sa-saopaulo-1** (baixa latência no Brasil), com SQLite em disco persistente da VM. Render fica como ambiente de teste/backup.
- **Contexto:** o free tier da Render tem **disco efêmero** — um deploy zerava o banco (álbum da fotógrafa sumia). A Oracle Always Free dá VM de verdade, disco persistente, 10 TB de tráfego/mês e **não expira**.
- **Como ficou:** VM `foton-server` (`VM.Standard.E2.1.Micro`, 1 vCPU / 1 GB + **2 GB de swap**), IP `152.67.46.113`. Ubuntu + nginx (80) → uvicorn (127.0.0.1:8000) → SQLite em `/opt/foton/data`. systemd com `Restart=always` e boot automático.
- **Alternativas:** Turso/Neon/Supabase (bancos gerenciados, mas free tier alheio e Supabase pausa em 7 dias) · Litestream+R2 (elegante, peça extra) · Render pago (~R$40/mês).
- **Aprendizados (registrados para não repetir):**
  1. **ARM sem estoque em São Paulo** — `VM.Standard.A1.Flex` deu "out of capacity" em 2/12 e 1/6. O script cai para **x86 E2.1.Micro** automaticamente (2 dessas são Always Free e quase sempre têm estoque).
  2. **Firewall em dois níveis** — Security List (nuvem) **e** iptables (dentro da VM). Abrir só um não funciona; o instalador faz os dois.
  3. **Cloud Shell em modo FIPS** recusa chaves ed25519 → usar **RSA**.
- **Consequências:** 1 GB de RAM é apertado para o ArcFace (~380 MB medidos) — daí o swap; se faltar fôlego, migrar para ARM quando houver estoque (o script já tenta ARM primeiro). **Falta HTTPS** (obrigatório para a câmera do convidado ligar) — próximo passo, com domínio.
- **Atualização (2026-08-28):** HTTPS resolvido (Let's Encrypt, `infra/https.sh`) no dia seguinte a este ADR. O gargalo de hoje não é RAM nem HTTPS — é **reputação do domínio** `duckdns.org` (Chrome mostra "Site perigoso"); ver ADR-0017.

## ADR-0015 — Reconhecimento facial em produção: InsightFace buffalo_s (SCRFD+ArcFace)
- **Status:** ACCEPTED — em uso em produção
- **Data:** 2026-08-24 (nunca documentado formalmente até agora — código e ADR haviam divergido)
- **Decisão:** o motor que roda em produção **não é** o YuNet+SFace da ADR-0009. É o
  **InsightFace `buffalo_s`** (SCRFD para detecção + ArcFace para embedding), ONNX/CPU,
  `det_size=640`, limiar de cosseno **0,25**.
- **Contexto:** o pacote `buffalo_s` do InsightFace embute os dois modelos com uma API
  pronta (`FaceAnalysis`) e pesa pouco (~16 MB), cabendo versionado no repo (ver `.gitignore`,
  que abre exceção só para ele). `det_size=320` deixava rosto de 90px **não detectado**
  (0/6 numa bateria de teste) — `det_size=640` corrigiu.
- **Justificativa:** 99,5% no LFW (medido), mesma família usada por plataformas líderes,
  sem custo por chamada, sem enviar rosto a terceiro (LGPD, ADR-0005).
- **Consequências:** o número de precisão da ADR-0009 (97,2%, YuNet+SFace) está **obsoleto** —
  não descreve o motor que roda hoje. `det_size=640` custa mais CPU que 320; mitigado por
  `Image.draft()` no pré-processamento (ver `docs/BENCHMARKS.md`, 2026-08-28).

## ADR-0016 — Simplificação do stack: um único processo (FastAPI + SQLite + HTML estático)
- **Status:** ACCEPTED — em uso em produção
- **Data:** 2026-08-24 a 2026-08-28 (retroativo — nunca documentado formalmente)
- **Decisão:** abandonado o desenho de 4 serviços da ADR-0010. Produção roda **um único
  processo Python** (`app/test_rig/rig.py`) que serve API **e** front-end (`app/web/index.html`
  via `StaticFiles`), com **SQLite** (`store.py`) no lugar de Supabase/Postgres, autenticação
  própria (PBKDF2 + token de sessão) no lugar de Supabase Auth, e **sem** Cloudflare R2 — as
  fotos ficam como BLOB no próprio SQLite.
- **Contexto:** a ADR-0014 já havia trocado a infra (Render→Oracle VM) por causa do disco
  efêmero. Na prática, ao construir o piloto real, o Supabase/R2/Netlify-para-o-app nunca
  chegaram a ser usados — o caminho mais simples (que cumpria "simplicidade é requisito",
  CLAUDE.md §4.3) foi manter tudo num processo só, com o Netlify sobrando só como **demo
  estática antiga** (não serve o app de produção).
- **Alternativas:** implementar a ADR-0010 como planejada (mais peças para operar sozinho,
  sem ganho medido) · manter o monólito (menos peças, mais fácil de depurar e fazer deploy
  com `git push`).
- **Justificativa:** o dono opera sozinho; menos serviços = menos coisa para quebrar. Cumpre
  o SLA medido (ver BENCHMARKS) sem a complexidade extra.
- **Consequências:** fotos como BLOB no SQLite limita escala (mitigação futura: R2, ver
  BLUEPRINT §9 "Depois") — hoje o disco tem folga (40,5 GB livres, medido). Sem Realtime do
  Supabase, o feed do convidado é **polling** (`/feed`, `/stats`), não push — funciona no
  volume medido, mas não escala para milhares de convidados simultâneos sem revisão.

## ADR-0017 — Domínio próprio para sair da reputação ruim do duckdns.org
- **Status:** ACCEPTED — em execução (DNS em propagação)
- **Data:** 2026-08-28
- **Decisão:** o app passa a responder também em `app.foton.app.br` (domínio próprio,
  registrado no Registro.br), mantendo `getfoton.duckdns.org` funcionando em paralelo.
- **Contexto:** o Chrome mostra **"Site perigoso"** ao abrir `getfoton.duckdns.org` no
  celular do convidado. Não é o certificado (TLS 1.3 válido) — é reputação de domínio:
  `duckdns.org` é muito usado em golpe, e o classificador do Safe Browsing pesa isso mais
  a página pedir câmera + nome + telefone. Isso mataria o piloto sozinho: ninguém escaneia
  um QR que abre alerta vermelho.
- **Alternativas:** pedir para o convidado ignorar o aviso (inaceitável — parece golpe de
  verdade) · trocar de provedor de DNS dinâmico (mesmo problema de reputação, outro domínio
  genérico) · **domínio próprio** (resolve na raiz).
- **Justificativa:** é a única correção real; qualquer outra é gambiarra.
- **Consequências:** certificado precisa cobrir os dois domínios (`infra/dominio.sh`,
  `--expand`); o painel mostra `FOTON_HOST` correto para a configuração de FTP da câmera;
  o duckdns **não é desligado** — QR já impresso, PWA instalado e o monitor externo não
  podem quebrar na troca.

## ADR-0018 — Web Share Target: o menu "Compartilhar" do Android vira entrada de fotos
- **Status:** ACCEPTED — em produção
- **Data:** 2026-08-29
- **Decisão:** o PWA declara `share_target` no manifest e o **service worker** atende o
  `POST /compartilhar` que o Android faz. As fotos são guardadas num cache próprio
  (`foton-compartilhado`), a página reabre em `/?compartilhado=<id>`, lê o lote, escolhe
  o evento e envia pelo caminho de sempre (`reduzir → /ingest → reconhecimento`).
- **Contexto:** a promessa feita à cliente é "clicar e a foto já ir pro Fóton". A Canon R8
  já resolve metade: `Funções de comunicação → Enviar para smartphone após o disparo →
  Envio automático` deposita cada foto no celular sozinha. Faltava o elo celular → Fóton.
  **Nem a R8 nem a T6s têm FTP** (verificado no menu das duas, presencialmente), então o
  servidor FTP do Fóton — que funciona — não serve para esta cliente.
- **Alternativas:**
  - **Só o seletor de arquivos** (o que existia): obriga abrir o app, achar o evento e
    navegar na pasta antes de selecionar. É o caminho longo.
  - **App Android nativo** vigiando a pasta: chega a zero gesto por foto, mas é outro
    artefato para construir, assinar e manter, e ela precisa instalar fora da loja.
  - **EOS Utility num notebook** + pasta vigiada: zero gesto e funciona nas **duas**
    câmeras, mas põe notebook e cabo no evento.
  - **Web Share Target:** nada para instalar além do próprio PWA, roda no que já existe.
- **Justificativa:** é o maior ganho por unidade de risco. Não toca no pipeline, não
  adiciona dependência, não cria rota nova de servidor que aceite foto — reaproveita o
  `/ingest` autenticado. **Não chega a zero gesto**: a seleção das fotos na galeria
  continua sendo humana (ver `docs/BENCHMARKS.md`). As duas alternativas de zero gesto
  ficam registradas acima para decisão do dono.
- **Consequências:**
  - O `activate` do service worker **não pode** apagar `foton-compartilhado` — apagaria um
    lote em trânsito. Está no filtro e tem teste (`tests/test_autorizacao.py`, seção 11).
  - O lote fica no cache só até a página consumi-lo; sobra de mais de 1h é descartada.
    Foto de evento é dado de terceiro, não pode virar entulho no celular.
  - `POST /compartilhar` existe também no servidor, **só para degradar**: devolve página
    explicando, em vez de 405. Ela **não ingere foto** — o POST do Android não carrega o
    token da conta, e aceitar arquivo sem dono abriria upload anônimo (a armadilha das
    "rotas destrutivas sem dono", já paga).
  - Só existe com o app **instalado** como PWA, e só no Android/Chrome. Sem instalar, o
    menu não aparece e o botão "Enviar foto da câmera" continua sendo o caminho.
  - PWA **já instalado** pode precisar ser reinstalado para o Chrome reler o manifest e
    registrar o alvo de compartilhamento.

## ADR-0019 — A fotógrafa troca o próprio login e a própria senha
- **Status:** ACCEPTED — em produção
- **Data:** 2026-08-29
- **Decisão:** rota `POST /conta/credenciais` (autosserviço) que troca login e/ou senha,
  exigindo a **senha atual** além da sessão. Renomear a conta migra `event.dono`,
  `session` e a chave `ftp_visto:<login>`. O campo de login do app deixa de exigir
  formato de e-mail.
- **Contexto:** só o admin trocava senha (`/admin/senha`). Quando a senha da cliente
  apareceu em texto puro num repo público, ela **dependia do dono** para se proteger —
  numa madrugada, num fim de semana, no meio de um evento. Isso é falha de produto, não
  só de higiene.
- **Alternativas:** só admin (o que havia — a cliente refém do fornecedor) · e-mail de
  recuperação (exige servidor de e-mail, dependência nova, e ela nem sempre tem o
  e-mail à mão no evento) · **autosserviço com a senha atual** (nada novo no stack).
- **Justificativa:** menor stack que resolve. Não adiciona dependência nenhuma.
- **Consequências:**
  - **Pede a senha atual mesmo com sessão válida.** Celular destravado esquecido na mesa
    da festa não pode virar "troco a senha e tranco a dona fora da própria conta".
  - **Renomear-se para um login de `FOTON_ADMINS` seria virar admin sem senha de admin.**
    Bloqueado com 403 e com teste dedicado — era o buraco real desta rota.
  - O login **é a chave primária** da conta. Sem migrar `event.dono`, os eventos dela
    virariam órfãos: convidado vendo as fotos e a fotógrafa sem ver o evento — exatamente
    a armadilha já paga. A `logo` é coluna de `photographer` e viaja sozinha (com teste).
  - **A senha do FTP muda junto**, porque é derivada do login. O app avisa na tela.
  - A troca **derruba todas as sessões**, inclusive a de quem trocou — a rota devolve um
    token novo para não expulsar a própria dona no meio do evento.
  - O login não precisa mais ser e-mail. O servidor **sempre** aceitou (`cria_conta` só
    normaliza); era o `input type="email"` que barrava.

## ADR-0020 — QR por foto: a amiga que aparece junto leva a foto na hora
- **Status:** ACCEPTED — em produção
- **Data:** 2026-08-29
- **Decisão:** o visualizador de foto do convidado ganha um botão **QR**, ao lado de
  Salvar e Compartilhar. O QR aponta para o **próprio app** com aquela foto aberta
  (`/?ev=CODE&foto=ID`), não para o `.jpg` cru.
- **Contexto:** cena real de festa — a convidada abre a foto e a amiga do lado também
  aparece nela. Hoje a saída é "me manda depois", que quase sempre não acontece. O
  Compartilhar do sistema resolve quando as duas têm WhatsApp aberto e se conhecem; o QR
  resolve **de celular para celular, sem trocar contato**.
- **Alternativas:** só o Compartilhar do sistema (exige app de mensagem e contato) · QR
  apontando direto para o `.jpg` (abre uma imagem solta numa aba, sem botão de salvar e
  sem marca do Fóton) · **QR apontando para o app** com a foto aberta.
- **Justificativa:** reaproveita o que já existe — a rota `/qr` do servidor e o próprio
  visualizador. Zero dependência nova. E quem escaneia **vê o Fóton**, com a marca
  d'água da fotógrafa na foto: cada QR desses é propaganda das duas.
- **Consequências:**
  - **Não abre nada que já não estivesse aberto.** `/img/{evento}/{foto}.jpg` sempre foi
    público; o QR só torna prático o que a convidada quer fazer com a própria foto.
  - **A retenção de 90 dias continua valendo.** Passou disso, o link morre e quem
    escanear vê "esta foto não está mais disponível" — aviso, não erro.
  - Foto de demonstração (`assets/pXX.jpg`) não tem endereço público: o botão **some
    sozinho** em vez de gerar um QR quebrado.
  - Com 3 ações na barra, o contador "1 / 8" se esconde abaixo de 400 px de tela.
  - **Aberto:** se um dia a foto deixar de ser pública (link com escopo/expiração, como
    a §7 do CLAUDE.md prevê), este QR passa a precisar de um token próprio.
    `UNKNOWN — REQUIRES EXPERIMENT` até haver decisão sobre link temporário.

## ADR-0021 — Retenção de biometria POR CONTA (álbum permanente)
- **Status:** ACCEPTED — em produção
- **Data:** 2026-08-29
- **Decisão:** coluna `photographer.ret_bio_dias`. `NULL` = política geral (7 dias);
  `0` = **não expira**; `N` = N dias. Ligado só pelo admin, em `/admin/retencao`.
- **Contexto:** apareceu um terceiro tipo de uso — **álbum permanente** (GLAMON, salão em
  Santos): as **mesmas pessoas** voltam toda semana. Com os 7 dias globais, cada
  colaboradora refaria a selfie a cada 7 dias, o que inviabiliza o uso.
- **Alternativas:** baixar a retenção global (**recusado** — enfraquece a proteção de todo
  mundo por causa de um caso) · ignorar e deixar refazer a selfie (mata o caso de uso) ·
  **por conta**, que é o que se fez.
- **Justificativa:** a retenção curta é uma proteção de dado sensível, não um detalhe de
  implementação. Afrouxar tem que ser **explícito, restrito e visível** — nunca o padrão.
- **Consequências:**
  - É do **admin**, pede confirmação na tela, e o painel mostra em quais contas está
    ligado. Ninguém liga sem querer.
  - **Só faz sentido com base legal para isso.** Álbum de empresa com colaborador tem
    relação continuada; festa com convidado desconhecido **não tem**. Não ligar por
    conveniência.
  - `docs/TESTES.md` seção [17]: a biometria da conta isenta sobrevive à limpeza e a das
    outras não — as duas metades testadas.
  - Padrão de créditos subiu de 20 para **100** (`FOTON_CREDITOS_INICIAIS`).

## ADR-0022 — Miniatura como COLUNA, não como arquivo
- **Status:** PROPOSED — decisão do dono
- **Data:** 2026-08-30
- **Problema observado:** o álbum GLAMON com 89 fotos rola pesado no celular. A causa é
  medida, não suposta: a grade mostra miniaturas de ~110 px, mas baixa a **foto inteira**
  (`/img/...`, 2048 px, ~400 KB). São **~35 MB e 89 decodificações de 2048 px** para
  desenhar quadradinhos. `loading="lazy"` já existe — ele adia, não emagrece.
- **Decisão proposta:** uma coluna `photo.thumb` (BLOB) com a mesma imagem a **320 px,
  q70 (~15 KB)**, gerada **na mesma passada que já decodifica a foto** no `process_image`,
  e servida por `/img/{event}/{id}.jpg?t=1`.
- **Por que não as alternativas:**
  - *Arquivo separado por foto*: dobra o número de objetos, cria um estágio novo no
    pipeline, e é exatamente o que se quer evitar antes do R2.
  - *Redimensionar a cada requisição*: gasta o único núcleo justamente quando 30
    convidados estão rolando a galeria — competindo com o reconhecimento.
  - *Deixar o navegador encolher*: é o que acontece hoje, e é o problema.
- **Por que a coluna resolve sem custo de pipeline:**
  - **Não é arquivo novo.** É a mesma linha, no mesmo banco, no mesmo backup.
  - **Não é estágio novo.** O `process_image` já tem a imagem decodificada em memória;
    é um `resize` a mais (~10 ms), não uma segunda decodificação.
  - **Custo de disco desprezível:** 15 KB × 8 (as 7 cópias de backup) = 120 KB por foto,
    contra 3,2 MB da foto tratada. Menos de 4% a mais.
  - **Ganho:** a grade de 89 fotos cai de ~35 MB para **~1,3 MB** — 26× menos.
- **Fotos que já existem:** gerar a miniatura **na primeira vez que for pedida** e
  guardar. Espalha o custo em vez de exigir uma migração que trava a VM.
- **Consequências:** `store.salva_foto` ganha um parâmetro; `/img` ganha um modo; o
  front pede `?t=1` na grade e a foto inteira só no visualizador. Reversível: sem a
  coluna preenchida, cai na foto inteira, como hoje.

## ADR-0023 — Vídeo de até 15 s (plano; depende do R2)
- **Status:** PROPOSED — **bloqueado por object storage**
- **Data:** 2026-08-30
- **Decisão proposta:** aceitar clipes de até 15 s, entregues ao convidado pelo mesmo
  reconhecimento facial das fotos. **Só depois do R2** — e essa ordem não é preferência,
  é aritmética.
- **Por que vídeo EXIGE o R2 antes:**
  - Um clipe de 15 s a 1080p pesa **20–40 MB**. Hoje as fotos moram no SQLite e o backup
    guarda **7 cópias do banco inteiro**: cada byte conta **8×**.
  - **Um clipe custaria 160–320 MB de disco.** Com 40 GB livres, ~150 clipes enchem tudo
    — e derrubam a produção da fotógrafa junto, porque é o mesmo disco e o mesmo banco.
  - Com o R2, o banco guarda só a **chave** e os vetores; o arquivo nunca entra no backup.
- **Como o reconhecimento funciona em vídeo:** extrair **1 quadro por segundo** (≈15
  quadros), rodar neles o SCRFD+ArcFace que já existe, e indexar o clipe para todo mundo
  que aparecer em qualquer quadro. Não é motor novo — é o mesmo, aplicado a alguns
  quadros.
- **O custo de CPU é o segundo bloqueio, e é medido:** hoje uma foto leva ~400 ms de
  processamento. 15 quadros ≈ **6 s de CPU por clipe**, num núcleo só que já é o gargalo
  da avalanche de selfie (P95 de 8,2 s). Vídeo **sem mais CPU** transformaria cada clipe
  numa parada de 6 s para todo mundo.
- **Ordem obrigatória:** (1) R2 · (2) mais CPU · (3) fila com prioridade (selfie na
  frente do vídeo) · (4) só então o vídeo.
- **A decidir quando chegar a hora:** 1 quadro/s é suficiente ou perde quem aparece de
  relance? Guardar o clipe original ou uma versão reduzida? Áudio entra na retenção
  LGPD como dado novo? `UNKNOWN — REQUIRES EXPERIMENT`.


---

## ADR-0024 — Cortar o sistema de créditos: tudo grátis, com login

**Data:** 2026-08-30 · **Estado:** aceita · **Decisão do dono**

**Contexto.** Cada evento novo gastava 1 crédito; a conta nascia com 100. O contador já
tinha causado um incidente real: o app repete o `POST /event` até 8 vezes quando a rede
está ruim, e um único evento chegou a queimar 8 créditos em silêncio (corrigido em
2026-08-29 com `ja_existia`).

**Decisão.** Nesta fase **não se gasta nem se bloqueia crédito**. Login continua
obrigatório — grátis não é anônimo.

**Por que não apagar as colunas.** `credits` e `credits_total` ficam na base. Apagá-las
exigiria migração num banco em produção com cliente real, para ganhar nada. Elas guardam
o histórico e alimentam o painel do admin.

**O risco que isto cria, e como está guardado.** Um contador desligado pela metade é pior
que um contador ligado: se alguém religar o desconto sem religar a recarga, a fotógrafa
é bloqueada **no meio de uma festa**. O teste `[21]` de `tests/test_autorizacao.py`, que
guardava "8 tentativas = 1 crédito", agora guarda o **oposto** — que nada é gasto.

**O substituto planejado** é limite de **upload**, não crédito: mede o que de fato custa
(disco e CPU) e é o único número que a fotógrafa entende sem explicação. Ver
`docs/PRODUTO.md` §3c. **Ainda sem COGS medido** — `UNKNOWN — REQUIRES EXPERIMENT`.

---

## ADR-0025 — O cliente não decide quem é admin

**Data:** 2026-08-30 · **Estado:** aceita

**O que estava errado.** `EH_ADMIN` era `/^admin@/i.test(email)`. Quando o login de
administração virou `admin` (sem arroba), o teste passou a dar **falso**: o painel de
administração existia, o servidor autorizava, e **o botão nunca aparecia**. Um mês de
painel invisível por causa de um regex no cliente.

**Decisão.** Quem sabe quem é admin é o servidor — a lista `FOTON_ADMINS`. `/me` já
informava; `/login` e `/signup` passam a informar também. O cliente **obedece**, não
adivinha. Regra geral: **autorização nunca se infere do formato de um dado no cliente.**

---

## ADR-0026 — Login com Google para fotógrafas: não agora

**Data:** 2026-08-30 · **Estado:** aceita — rejeição fundamentada, não ausência de decisão

**Decisão.** O Fóton **não** oferece "Continuar com Google" nesta fase. Login continua
sendo só e-mail/senha (ADR-0019), com o autosserviço de troca já existente
(`/conta/credenciais`). A rejeição é condicionada a um gatilho explícito (fim desta ADR),
não é "nunca".

### 1. Que problema resolveria hoje — nenhum medido, e o canal que "ajudaria" já existe

Hoje há 3 contas em produção (Patrícia, Carol, GLAMON), todas provisionadas à mão pelo
dono. Ninguém jamais pediu recuperação de senha. Google login não reduziria o trabalho do
dono — ele continuaria criando a conta e vinculando o evento.

A premissa de que Google "ajudaria um canal de auto-cadastro futuro" (BLUEPRINT §9,
antes desta ADR) é parcialmente falsa: **o canal de auto-cadastro já existe e está no
ar** — `POST /signup` (`app/test_rig/rig.py:229`) é uma rota aberta, sem convite, que só
bloqueia quem tenta se registrar com um login da lista `FOTON_ADMINS`. Qualquer pessoa já
pode criar a própria conta com e-mail/senha hoje, sem uma linha de código nova. O que o
Google acrescentaria a isso não é *abrir* um canal — é reduzir o atrito de preencher dois
campos num formulário que já é aberto. É um ganho real, mas pequeno, e sem ninguém hoje
esbarrando nesse atrito.

Contra esse ganho pequeno pesa um negativo concreto e específico deste público: a
fotógrafa às vezes fotografa com **celular emprestado** (registrado no contexto desta
sessão). Numa tela de "Continuar com Google", o Android tende a sugerir a conta Google
**de quem é o dono do aparelho**, não da fotógrafa — mais confuso que digitar login e
senha, não menos. É o tipo de fricção que o desenho Bauhaus das telas existe para evitar.

### 2. Custo de implementação — não é trivial, e esbarra na ADR-0019

- **Biblioteca:** nenhuma dependência OAuth existe no projeto hoje (`requirements.txt`
  não tem `authlib`, `httpx` nem `requests`). A opção natural para Starlette/FastAPI é
  **Authlib** (`authlib.integrations.starlette_client.OAuth`) — mas é uma dependência
  nova, e o CLAUDE.md §4.3 exige justificativa para cada uma ("menor stack que cumpra o
  SLA"). Ainda não há justificativa medida (ver item 1).
- **Rotas novas:** no mínimo duas — `GET /auth/google/login` (redireciona para o Google)
  e `GET /auth/google/callback` (troca o código, busca o e-mail verificado, cria ou casa
  a conta, emite token de sessão pelo mesmo `store.novo_token` de hoje). O front, que é
  uma página só (`app/web/index.html`), precisaria tratar o retorno do redirect como já
  trata outros estados via querystring (padrão existente em `/?ev=&foto=` da ADR-0020).
- **Schema — o ponto que a investigação revelou e o prompt não previa:** `photographer`
  tem `email TEXT PRIMARY KEY, senha TEXT NOT NULL` (`store.py:17-19`). A ideia óbvia —
  "casar a conta pelo e-mail que o Google devolve" — **esbarra na ADR-0019**: aquela
  decisão tirou a exigência de formato de e-mail do campo de login exatamente para não
  prender a fotógrafa a um endereço real. Isso significa que **o login de uma conta em
  produção pode não ser um e-mail válido**, e casar automaticamente por igualdade de
  string com o e-mail do Google seria voltar a assumir algo que a própria ADR-0019
  removeu. Pior: casar uma conta existente pelo e-mail só porque bateu string abre uma
  superfície de sequestro de conta — nada hoje verifica que o dono do login "sabe" aquele
  e-mail, então um Google account com e-mail igual a um login por coincidência **não
  prova** ser a mesma pessoa.
  A forma correta exigiria uma coluna nova e estável — `google_id` (o `sub` do token,
  imutável, nunca o e-mail) — casando **só** por esse id, nunca por igualdade de texto
  com o login existente. Contas criadas via Google e sem senha escolhida receberiam um
  hash de senha aleatório e inutilizável (não uma coluna `senha` opcional — mantém o
  `NOT NULL` de hoje sem migração de nulidade). Isso é código novo real, não uma
  configuração.
- Nada disso é "não dá para fazer" — é "não é barato", e o custo cai justamente na área
  (identidade da conta) que a ADR-0019 acabou de deixar mais flexível.

### 3. Onde vive o client secret — mesmo rigor da semente do FTP, mas não o mesmo mecanismo

A semente do FTP (`ftp_camera.py:124`) é **autogerada** e vive no banco
(`store.segredo`, com fallback a env var) — não serve de modelo direto aqui, porque o
client secret do Google **não é gerado por nós**, é emitido pelo Console do Google e
tem que ser guardado tal como veio.

A única opção correta, com o repositório público: variável de ambiente na VM, nunca no
git — o mesmo princípio do CLAUDE.md §7 ("credenciais nunca no código").

Achado operacional relevante: `infra/instalar-foton.sh` **reescreve o arquivo do
systemd** inteiro (`/etc/systemd/system/foton.service`, linhas 47-61) toda vez que roda.
O auto-update de 2 min (`foton-update.timer`) **não** toca nesse arquivo — só faz
`git reset --hard` + `systemctl restart` — mas um reinstall completo (o script inteiro,
rodado via Cloud Shell para mudança de infra, ex.: migração para ARM cogitada na
ADR-0014) apagaria qualquer `Environment=` adicionado à mão para o secret, porque o
heredoc é fixo e commitado. Se um dia isto for implementado, o secret **não pode** ser um
`Environment=` colado à mão no unit — tem que ser `EnvironmentFile=/etc/foton.env`
referenciado (por **caminho**, não por valor) dentro do heredoc committed, apontando para
um arquivo que existe só na VM, criado uma vez à mão e nunca versionado. Sem isso, a
primeira reinstalação de infra depois de configurar o Google quebraria o login Google em
produção silenciosamente — a mesma classe de armadilha já paga com `FOTON_ADMINS`.

### 4. O que o dono precisaria fazer fora do código (não inventado aqui)

Sem credencial real, o máximo responsável é listar os passos, não fabricar valores:
1. Criar um projeto no **Google Cloud Console**.
2. Configurar a **tela de consentimento OAuth** (nome do app, e-mail de suporte, logo).
3. Registrar o **URI de redirecionamento** exato (`https://app.foton.app.br/auth/google/callback`
   — e provavelmente também o domínio antigo `getfoton.duckdns.org`, no mesmo espírito de
   "não quebrar o que já está impresso/instalado" da ADR-0017).
4. Gerar **Client ID + Client Secret**, e colocar o secret na VM como descrito no item 3
   — nunca no repo, nunca colado numa mensagem que vire commit.
5. **Ponto que pesa contra, e ecoa a ADR-0017:** enquanto o app OAuth não passa pela
   verificação do Google (exige política de privacidade publicada, prova de propriedade
   do domínio, e para "External" pode levar dias), a tela de login mostra o aviso
   **"O Google não verificou este app"** — para o mesmo público não-técnico que a
   ADR-0017 protegeu do aviso "Site perigoso" do Chrome. Trocar um aviso assustador por
   outro não é o ganho que se está buscando.

### 5. Convivência com "login por selfie" (`docs/PRODUTO.md` §3)

Não competem — são mecanismos diferentes e resolvem problemas diferentes. O bloqueio
central do login por selfie é a falta de e-mail para o segundo fator ("Rosto não é
senha… Não temos e-mail", PRODUTO.md §3, itens 2-3) mais a severidade de um falso
positivo virando login em conta errada. O Google **entrega um e-mail verificado**, o que
tecnicamente atenua o item 3 daquela lista — mas não entrega capacidade de **enviar**
e-mail (recuperação de senha continua sem infra própria) nem muda o limiar de 0,25 usado
para casar fotos, que a própria PRODUTO.md já registra como impróprio para autenticação.
Se um dia o login por selfie avançar, o Google pode virar a fonte do "e-mail" que falta
no fator 2 — mas isso é otimização de uma ideia hoje parada por decisão do dono, não uma
razão para adiantar o Google agora.

### Gatilho de reversão (escrito por extenso)

Revisitar quando **qualquer um** destes acontecer:
- existir um **canal de aquisição público de verdade** direcionando estranhos para
  `/signup` (ex.: o "site de marca" do BLUEPRINT §9 item 5 rodando com tráfego pago ou
  orgânico) — aí o atrito de dois campos passa a ter volume que justifica o custo do
  item 2 e o aviso do item 4;
- alguém pedir **recuperação de senha** de verdade (ainda não aconteceu);
- o domínio `foton.app.br` tiver reputação/verificação suficiente para não disparar o
  aviso "app não verificado" do item 4 (paralelo direto à condição que resolveu a
  ADR-0017).

### Consequências
- Nenhuma mudança de código nesta sessão. `/signup`, `/login`, `/conta/credenciais`
  seguem exatamente como estão.
- Se o gatilho disparar no futuro: exige plano escrito antes de código (biblioteca,
  coluna `google_id`, onde mora o secret via `EnvironmentFile`, como a conta com senha
  continua funcionando idêntica), as 4 suítes de `tests/todos.sh` passando, e teste
  manual em produção confirmando que o login antigo não regrediu — os mesmos critérios
  já deixados em `docs/PROMPT-PROXIMA-SESSAO.md`.

---

## ADR-0027 — Site de marca sem biblioteca de smooth-scroll (Lenis removido)

**Data:** 2026-08-30 · **Estado:** aceita

**Decisão.** O site de marca (`site/index.html`) deixa de usar **Lenis**. A rolagem
passa a ser a **nativa do navegador**, com `scroll-behavior:smooth` só para os links
âncora. GSAP + ScrollTrigger continuam — a animação não dependia do Lenis.

**Contexto.** O dono relatou, testando no navegador dele: *"a rolagem do botão do mouse
não funciona"*. O Lenis sequestra o evento de roda para interpolar a rolagem; quando essa
interpolação briga com o ambiente (roda de mouse com passo grande, aceleração do SO,
janela sem foco), o resultado é rolagem travada ou que não responde. É o modo de falha
clássico dessa classe de biblioteca.

**Alternativas.** Ajustar parâmetros do Lenis (`duration`, `smoothWheel`) — tentaria
adivinhar o hardware do usuário, e o benefício é puramente estético · trocar por
Locomotive Scroll — mesma classe de problema, outra dependência · **remover** e usar
rolagem nativa.

**Justificativa.** A rolagem funcionar é requisito; rolagem *interpolada* é enfeite. Uma
dependência que quebra a interação mais básica da página não paga o próprio custo
(CLAUDE.md §4.3: menor stack que cumpre o objetivo). ScrollTrigger funciona igual sem
engine de smooth-scroll nenhuma — nada de animação foi perdido.

**Consequências.**
- Uma dependência a menos vendorizada no HTML (~10 KB de JS removidos).
- `gsap.ticker.lagSmoothing(0)` **precisou ser mantida**: ela morava dentro do bloco do
  Lenis, mas não é dele. Sem ela o GSAP "absorve" travadas do navegador em vez de tocar
  a timeline, e a animação de abertura ficou presa no meio. Achado ao remover o Lenis —
  ver armadilha em `BLUEPRINT.md` §7.
- `scroll-behavior:smooth` **não respeita `prefers-reduced-motion` sozinho**; foi preciso
  desligá-lo explicitamente por media query. O resto do arquivo já respeitava.
- Regra que fica: **efeito de rolagem não pode custar a rolagem.** Antes de adicionar
  qualquer biblioteca que intercepte roda/toque, testar com mouse de verdade.

---

## ADR-0028 — Look por conta: curva leve na passada que já existe (não é editor)

**Data:** 2026-08-30 · **Estado:** aceita — em produção

**Decisão.** Cada conta pode escolher **um look** (`quente`, `frio`, `filme`, `vivo`,
`pb`) aplicado a **toda foto nova** no `process_image`. É uma **curva por canal** via
`Image.point()` — uma passada em C sobre a imagem que o pipeline **já decodificou**.
Coluna `photographer.look`; `NULL` = nenhum look, e o pipeline fica **idêntico** ao que
sempre foi.

**Contexto.** A Patrícia quer "tratar as fotos antes de irem pro Fóton" (presets). Ao
destrinchar o pedido, havia duas leituras muito diferentes:
- **Ela trata no Lightroom e depois sobe:** funciona hoje, custo zero de código — mas
  **mata a promessa do produto**, porque tratar leva minutos e o Fóton se vende como
  "durante o evento".
- **O Fóton vira editor:** colide com a **ADR-0008** (tratamento = watermark +
  otimização, sem edição de cor no MVP) e com a aritmética — 1 vCPU que já é o gargalo
  medido (P95 de 8,2 s na avalanche de selfies).

**Justificativa.** O que a fotógrafa quer é **a foto sair com a cara dela**, não rodar
Lightroom na nuvem. Um look fixo por conta entrega isso pelo mesmo truque que a
ADR-0022 usou na miniatura: aproveitar a decodificação que já aconteceu, em vez de
criar um estágio novo no pipeline.

**Medido** (máquina de desenvolvimento, imagem sintética 1200×800 com pele, céu e preto):

| look | efeito verificado | custo |
|---|---|---|
| (nenhum) | referência | 20,1 ms |
| quente | pele 222→**240** no vermelho, azul 141→128 | 29,4 ms |
| frio | vermelho 222→213, azul 141→**156** | 22,0 ms |
| filme | preto 12→**24** (o cinza de filme) | 21,9 ms |
| vivo | saturação acima, contraste em S | 22,1 ms |
| pb | cinzas neutros | 17,4 ms |

**+2 a 9 ms** sobre os ~530 ms do processamento — **menos de 2%**. Número da VM ainda
não medido: `UNKNOWN — REQUIRES EXPERIMENT`, mas a ordem de grandeza se mantém porque
`point()` é uma passada linear em C.

**Regra de ouro, verificada por teste.** Look vazio **ou** desconhecido devolve bytes
**idênticos** aos de hoje. `aplica_look` é envolta em `try/except` pela mesma razão do
`_thumb`: **foto sem look é melhor que foto nenhuma** — nada aqui pode derrubar o ingest.

**Consequências.**
- Vale só para foto **nova**. Não reprocessa o passado: mudaria debaixo do pé uma foto
  que a convidada já pode ter baixado.
- O look entra **antes** da marca d'água, de propósito — a curva é para a foto, não para
  a marca. Aplicar depois tingiria o logo da fotógrafa junto.
- O **cardápio vem do servidor** (`GET /conta/look`), não de uma lista no cliente. É a
  regra da ADR-0025 aplicada: o cliente obedece, não adivinha.
- A tela mostra uma **amostra visual** de cada look, não só o nome — "Quente" não
  significa nada sozinho para quem escolhe com o olho.
- **Não fecha a porta do editor de verdade.** Se um dia houver CPU sobrando e demanda
  medida, isto vira o padrão e o editor é outra ADR.

---

## ADR-0029 — Buracos de LGPD tapados: a rota mais crítica não tinha teste

**Data:** 2026-08-30 · **Estado:** aceita — em produção

**Contexto.** Auditoria de conformidade feita lendo o código, não os documentos. O que
existe e funciona: política publicada (`GET /privacidade`), consentimento no fluxo (24
pontos no front), **selfie nunca armazenada** (nenhum `INSERT` de selfie existe),
retenção **automática de verdade** (thread daemon a cada 12 h, `RET_BIO`=7 d,
`RET_FOTO`=90 d), retenção por conta (ADR-0021), sem PII em log. Dois furos, porém:

**1. `POST /convidado/excluir` não tinha um único teste.** É a rota do **direito de
exclusão** (LGPD Art. 18) e é a **condição nº 3** da decisão registrada em
`docs/PRODUTO.md` §3b-2 — é ela que sustenta o argumento *"quem registrou foi o dono do
evento; reclame com ele"*. Num refactor, ela podia quebrar em silêncio e derrubar junto
o alicerce jurídico daquela decisão. **A rota mais importante para conformidade era a
menos protegida do sistema.**

**2. A limpeza engolia os próprios erros.** `except Exception: pass` na thread de
expiração: se a expiração de **biometria** falhasse, ninguém ficaria sabendo — podia
estar parada há meses. Conformidade falhando muda.

**Decisão.**
- Seção `[24]` em `tests/test_autorizacao.py`, com 10 checagens: a saída **não exige
  login** (a convidada não tem conta), a biometria **some de verdade**, o feed morre
  junto, apagar duas vezes não quebra, id inexistente não apaga nada, a expiração
  automática continua devolvendo contagem, e o app **de fato** chama a rota.
- A thread de limpeza passa a logar **sempre** — inclusive quando não havia nada a
  expirar, porque sem isso não se distingue "rodou e não tinha nada" de "nunca rodou" —
  e loga `status:"FALHOU"` com o erro em vez de engolir.

**Consequência / o que fica em aberto.** A condição nº 1 daquela mesma decisão —
**contrato com o organizador** declarando que ele tem base legal para os dados que
cadastra — **continua não existindo**. É documento, não código, e segue pendente.
**Público de menores de idade está fora do escopo por decisão do dono (2026-08-30)**:
seria LGPD **Art. 14** (consentimento específico de um dos pais) somado ao Art. 11
(dado sensível) — regime jurídico diferente, que exige decisão antes de qualquer tela.

> ⚠️ **Histórico de 2026-09-12:** o dono decidiu incluir crianças na Foto'n Fiesta
> (ADR-0036) e, no mesmo dia, **voltou atrás** — a v1 é só para maiores. **Este parágrafo
> continua valendo nos três modos**; a ADR-0036 guarda o desenho para quando houver parecer
> jurídico.

---

## ADR-0030 — Perfil de conta: uma estrutura, três peles (não são três apps)

> **Atualização 2026-08-30 — a ADR foi completada.** Até aqui `_perfil()` era *derivado*
> (`empresa` se a coluna empresa, senão `pro`), então a pele **`social` nunca saía do
> servidor**: ela existia no app e era código inalcançável. Agora existe
> `photographer.perfil` (ALTER guardado; **NULL = deriva como antes**, então nenhuma
> conta existente mudou de tela — medido: migração de 15,8 ms num banco antigo com
> dados, `perfil` NULL e créditos preservados) e `/admin/perfil` com seletor no painel.
> **A regra "perfil não abre porta" continua valendo e agora está travada por teste:**
> marcar alguém como pele `empresa` NÃO concede os poderes de empresa — quem manda
> segue sendo a coluna `empresa` (`_exige_elevacao`) e `FOTON_ADMINS`.
> Isto é o **pré-requisito do Fóton Festa** (PRODUTO §2): sem pele `social` atribuível,
> não havia como uma conta ser "rolê" em vez de "evento".

**Data:** 2026-08-30 · **Estado:** aceita — decisão de direção do dono

**Contexto.** `docs/PRODUTO.md` §1: não são três produtos — é um motor com três portas
(Patrícia/pro · GLAMON/empresa · Ana/social). O dono confirmou a tese em 2026-08-30 e
pediu identidade própria para cada frente. O front é um HTML de ~205 KB sem framework;
desenhar três painéis à mão triplicaria a superfície de bug num código que já pagou
caro por armadilhas repetidas (BLUEPRINT §7).

**Decisão.** Cada conta tem um **perfil de apresentação** — `pro` | `empresa` |
`social` — **declarado pelo servidor** em `/signup`, `/login` e `/me` (regra da
ADR-0025: o cliente obedece, não adivinha). O perfil controla exatamente **três
coisas**, todas de apresentação:

1. **Vocabulário** — evento / álbum / rolê, numa tabela única (`VOCAB`) aplicada por
   `aplicarPerfil()` sobre elementos marcados com `data-voc`/`data-voc-ph`. Mata as
   trocas improvisadas que existiam espalhadas.
2. **Quais blocos aparecem** — elementos com `data-so="pro,..."`: o cartão de câmera
   /FTP e o link "Conectar câmera" são ferramenta de fotógrafa profissional; a conta
   de empresa (fotografa de celular) e a social não os veem. Marca d'água fica para
   pro **e** empresa (uma empresa tem logo), some para social.
3. **Tokens de cor** — uma classe `perfil-*` no `body` troca `--accent`/`--accent-2`/
   `--accent-soft`. Nenhum CSS de layout novo.

**O que o perfil NÃO controla: fluxo e poder.** Autorização continua sendo `empresa`
no servidor (`_exige_elevacao`) e `admin` na lista `FOTON_ADMINS`. Perfil errado
mostra a palavra errada — nunca abre nem fecha porta.

**Derivação, sem migração.** Nesta fase o servidor **deriva** o perfil:
`empresa=1 → 'empresa'`, senão `'pro'`. `'social'` é valor reservado — só passa a ser
atribuível quando a frente da Ana (PRODUTO §2) existir; criar coluna/rota agora seria
construir à frente da demanda (mesmo raciocínio da ADR-0026). O front tem fallback
(`SESSAO.perfil` ausente → deriva de `empresa`) para sessão em cache de antes do deploy.

**Por que não as alternativas.** *Três HTMLs/painéis*: triplica bug e manutenção num
arquivo que é um só de propósito. *Detectar no cliente* (ex.: pelo nome da conta):
viola ADR-0025. *Coluna `perfil` no banco já*: não há quem a use — YAGNI medido.

**Reversível.** Sem a classe no body e sem `data-voc` preenchido, o app fica idêntico
ao de hoje; `social` inexistente cai em `pro`.

**Consequências.** `/signup` e `/login` passam a devolver também `empresa` (antes só o
`/me` devolvia) e `perfil`; testes novos nas seções [25] de `test_autorizacao.py` e
`test_front.py` guardam o contrato.

---

## ADR-0031 — Backup fora da VM: instalado, rodou, provou

**Data:** 2026-08-31 · **Estado:** aceita — em produção

**Decisão.** `infra/backup-externo.sh` foi executado (Cloud Shell da Oracle, com o dono
logado) e instalado como serviço permanente na VM. O banco de produção agora tem uma
**terceira cópia**, fora do disco da VM: Cloudflare R2, bucket `foton-backup`, conta
gratuita até 10 GB/mês.

**Contexto.** Era o único risco irreversível do sistema (`docs/BACKUP.md` item 1): as 7
cópias diárias moravam no mesmo disco da mesma VM que o banco — perder a máquina (Always
Free pode ser recuperada por inatividade) levava o acervo do GLAMON junto com elas.

**Como foi feito.** Sessão conduzida por agente com acesso ao Chrome já autenticado do
dono (extensão `claude-in-chrome`), dirigindo o navegador real dele:
1. Bucket R2 `foton-backup` criado no painel Cloudflare (conta `Luizoak@gmail.com`,
   mesma conta da zona DNS de `foton.app.br`), região automática, storage Standard,
   privado.
2. Token de API criado com escopo **restrito ao bucket** (`Object Read & Write`,
   não "todos os buckets"), tipo **Account API Token** (sobrevive independente da
   sessão pessoal — é o recomendado da própria Cloudflare para sistema de produção).
3. **Regra seguida à risca:** o agente nunca digitou a chave nem o segredo em campo
   nenhum — só o dono copiou do painel Cloudflare e colou no Cloud Shell
   (`export R2_CHAVE=...` / `export R2_SEGREDO=...`). O agente só preparou as variáveis
   não sensíveis (`R2_CONTA`, `R2_BALDE`) e disparou o comando final via SSH.
4. Script instalou `rclone`, gravou as credenciais em `/root/.config/rclone` (modo 600,
   só root lê), criou o timer diário (`foton-backup-externo.timer`, depois do backup
   local) e **provou na hora**: enviou o backup mais recente e listou o bucket.

**Prova real (2026-08-31):**
```
enviado: foton-2026-08-31.db (54M)
-- o que existe no R2 hoje --
 55709696 foton-2026-08-31.db
PRONTO. O acervo agora sobrevive a perda da VM.
```

**O que isso muda em `docs/BACKUP.md`.** O item 1 ("Perder a máquina") deixa de ser
`SCRIPT PRONTO, FALTA RODAR` — está resolvido. Os itens 2 (`restaurar-teste.sh` no
timer, recusando sobrescrever quando reprovar) e 3 (tirar o `cp` de emergência) continuam
abertos, mas já não são o risco catastrófico — agora é "perco um dia", não "perco tudo".

**O que ainda falta, registrado para não perder de vista:**
- O tamanho real do banco em produção nunca tinha sido medido antes: **54 MB** (era
  `UNKNOWN — REQUIRES EXPERIMENT` em `docs/BACKUP.md`). Cabe folgado no teto grátis do
  R2 (10 GB) por muito tempo.
- Retenção no R2 é 30 dias (script já cuida disso); local continua 7 cópias rotativas.
- `restaurar-teste.sh` prova que um backup *local* restaura — ainda não foi rodado
  puxando a cópia *do R2* de volta. Prova de restauração completa a partir da nuvem
  segue como `UNKNOWN — REQUIRES EXPERIMENT`.

**Consequências.** Nenhuma mudança de código nesta sessão — é infraestrutura pura. O
segredo do R2 nunca passou pelo repositório, pelo chat ou por este documento (CLAUDE.md
§7). O timer roda diariamente, sem intervenção manual daqui pra frente.

---

## ADR-0032 — Site de marca: Netlify → Cloudflare Pages (crédito free acabou)

**Data:** 2026-08-31 · **Estado:** aceita — em produção

**O que aconteceu.** O time Netlify (`Glamon`, plano Free) esgotou o crédito de build do
ciclo (13/ago–12/set) e passou a **pular** todo deploy novo — confirmado no próprio
painel: `main@6a045af` (o commit desta sessão, CTA de WhatsApp) apareceu como *"Skipped
due to account credit usage exceeded"*. O site publicado continuava no ar, só congelado
numa versão antiga (`main@540429c`, dois commits atrás). Sem crédito extra até 12/09 —
a não ser fazendo upgrade pago, que o dono não pediu.

**Decisão.** Mover a publicação do site de marca (`site/index.html`, estático, sem
build) de Netlify para **Cloudflare Pages**, na mesma conta Cloudflare que já hospeda o
DNS de `foton.app.br` e o bucket de backup (ADR-0031). Zero mudança de código: mesmo
repositório público (`LPCDC/foton`), mesma pasta (`site`), sem comando de build — as
mesmas configurações do `netlify.toml` (`publish = "site"`, `command = ""`).

**Por que Cloudflare Pages e não outra alternativa.**
- **Já é a mesma conta** que gerencia a zona DNS — ativar domínio customizado ajusta o
  CNAME sozinho, sem repetir o processo manual feito na migração original para o
  Netlify (`docs/DNS-MIGRACAO.md`).
- Tier grátis generoso para este caso (500 builds/mês) — não deveria repetir o problema
  tão cedo.
- Zero custo, zero dependência nova além da que já existia.

**Como foi feito.** Sessão conduzida por agente dirigindo o Chrome já logado do dono
(mesmo padrão da ADR-0031):
1. Projeto Cloudflare Pages `foton` criado, GitHub App autorizado com escopo **restrito
   só ao repo `foton`** (não "todos os repositórios" — o padrão sugerido pelo GitHub).
   Autorização confirmada pelo dono via passkey (biometria) — passo que o agente não
   pode fazer por ele.
2. Build settings: `site` como diretório de publicação, sem comando de build, branch
   `main`. Deploy do commit `6a045af` (o mesmo que estava preso no Netlify) — sucesso,
   publicado em `foton.pages.dev`.
3. Domínio customizado `foton.app.br` adicionado direto pelo dono (o harness do agente
   bloqueou a ação de digitar o domínio — classificador de segurança tratando "mudar
   onde o domínio de produção aponta" como ação sensível demais para automação sem
   supervisão direta, mesmo com autorização ampla já dada na conversa).
4. `www.foton.app.br` adicionado do mesmo jeito — Cloudflare mostrou o diff exato do
   registro (`CNAME www` de `getfoton.netlify.app` para `foton.pages.dev`) antes de
   aplicar, o dono confirmou, o agente clicou "Activate domain".

**Prova real (2026-08-31, verificado por IP forçado — `curl --resolve`, contornando
cache de DNS local):**
```
foton.app.br      -> Server: cloudflare, contém o link wa.me novo
www.foton.app.br  -> Server: cloudflare, contém o link wa.me novo
app.foton.app.br  -> intocado (A record direto pra VM, nunca fez parte desta migração)
```

**O que fica pra trás.** O projeto Netlify (`getfoton`) continua existindo, publicado,
mas **não é mais a fonte de verdade** — `netlify.toml` no repo é agora um artefato
histórico, inofensivo (Netlify só o lê se alguém reconectar o projeto lá). Não foi
apagado nesta sessão; decisão de descomissionar de vez fica para quando o dono quiser.

**Consequências.**
- `BLUEPRINT.md` §2 atualizado: site de marca agora é Cloudflare Pages, não Netlify.
- Deploy do site volta a ser automático a cada `git push` — sem depender de crédito de
  terceiro que pode esgotar de novo sem aviso.
- **Regra que fica:** para infraestrutura em conta de terceiro (Netlify, Cloudflare,
  Oracle), checar o painel de billing/crédito faz parte do diagnóstico — "não
  atualizou" nem sempre é bug de webhook ou de token.

---

## ADR-0033 — Paper cuts de engenharia: `httpx` nos requisitos e startup migrado para `lifespan`

**Data:** 2026-09-10 · **Estado:** aceita

**O que aconteceu.** Dois problemas de manutenção, nenhum deles visível para quem usa
o produto:

1. Uma **instalação limpa não rodava a suíte**: `requirements.txt` não lista o `httpx`,
   que o `TestClient` do starlette exige.
2. `@app.on_event("startup")` está **deprecado desde o FastAPI 0.93**. Medido aqui em
   2026-09-10: registrar um handler com `on_event` emite **2 `DeprecationWarning`** por
   registro no FastAPI 0.124.0.

**Decisão.**
1. `httpx>=0.27,<1` entra em `requirements.txt` como dependência **de teste** (não de
   runtime), com comentário explicando a escolha.
2. O startup migra de `@app.on_event("startup")` para o context manager `lifespan`
   (`FastAPI(..., lifespan=_lifespan)`), mantendo a **mesma ordem**: banco → modelo
   facial → FTP (opcional) → thread de expiração LGPD (12 h). O `yield` marca o ponto
   em que o servidor começa a atender.

**Por que `httpx` e não `httpx2` — medido nos dois extremos (2026-09-10):**

| starlette | mensagem de erro do TestClient | `httpx` (0.28.1) funciona? |
|---|---|---|
| 0.50.0 (ambiente atual desta máquina) | "requires the **httpx** package" | sim |
| 1.6.0 (o que o pip traz hoje em venv limpa) | "requires the **httpx2** package" | **sim**, com `StarletteDeprecationWarning` |

Ou seja: `httpx` é o único que funciona nos **dois**; `httpx2` quebraria quem estiver em
starlette antigo. O aviso de depreciação do TestClient em starlette 1.6 é aceito
conscientemente — é ruído de teste, não de produção, e some quando o projeto migrar para
`httpx2` (aí sim, quando o piso de versão permitir).

**Prova real (2026-09-10, tudo rodado e lido, nada presumido):**
- `bash tests/todos.sh` → **346 checagens verdes** (31 + 276 + 23 + 16) no ambiente
  atual (FastAPI 0.124.0 / starlette 0.50.0).
- As mesmas 4 suítes → **346 verdes** também numa venv limpa com **FastAPI 0.141.1 /
  starlette 1.6.0** — é esta a prova de que a instalação limpa passou a funcionar.
- **Boot real de uvicorn** com o modelo de verdade (não o dublê da suíte): os 4 estágios
  na ordem — `{"stage":"warm","status":"ready"}` → `{"stage":"ftp","status":"ouvindo",
  "porta":2121}` → `{"stage":"lgpd","acao":"expirou",...}` → `Application startup
  complete`; ONNX carregado (`det_500m` + `w600k_mbf`, `det-size 640`); `/health` 200
  com `db_ok:true` e `engine_carregado:true`; **zero avisos no log do boot**.

**Honestidade sobre o que a suíte NÃO cobre.** O `TestClient` usado **sem** `with` não
dispara os eventos de ciclo de vida — nem `on_event` antes, nem `lifespan` agora. Então
**as 346 checagens não exercitam o startup, e não exercitavam antes**. Quem prova essa
mudança é o boot real acima, não a suíte. Isso vale como aviso para a próxima sessão:
suíte verde aqui não é evidência sobre inicialização.

**Consequências.**
- Nenhuma mudança de contrato, rota, schema ou tela. Para fotógrafa, salão e convidado:
  **nada muda**.
- A mudança em `requirements.txt` é **inerte para a VM**: o auto-update só puxa código,
  não reinstala dependências (§6 do handoff / regra do projeto). Só afeta setup limpo e CI.
- Semântica de falha preservada: `store.conn()` sem catch amplo → se o banco não abre, o
  processo não sobe (igual ao antigo); `_face()` falha → log `warm fail` e o app sobe
  **sem** modelo facial. Esse segundo caso é **pré-existente**, não foi introduzido aqui,
  e é justamente por isso que `engine_carregado:false` no `/health` é ALARME
  (BLUEPRINT §8) — o app aceita foto e não reconhece ninguém.
- Binding tardio confirmado no boot real: `_lifespan` referencia `ingerir_bytes`,
  `RET_BIO` e `RET_FOTO`, todos definidos depois no módulo — resolvidos em runtime,
  quando o processo sobe, e não no import.

**Procedência (para quem ler daqui a seis meses).** O trabalho veio pronto de outra
sessão (patch `07c5201`, documento `foton-handoff-supercomputer-2026-09-10.md`). O patch
foi **lido linha a linha** e re-aplicado à mão aqui — `git am`/`git apply` foram
bloqueados pelo modo automático desta sessão —, então o SHA final difere do original; o
conteúdo funcional é o mesmo, com duas diferenças deliberadas: (a) o comentário
`# LGPD: expiração roda no boot e a cada 12h` foi **mantido** (o patch o removia), e
(b) o texto sobre `httpx2` foi trocado pela tabela medida acima, porque a afirmação
original não se reproduzia no ambiente desta máquina até eu testar numa venv limpa —
onde se confirmou. **Regra que fica:** afirmação sobre versão de dependência é sobre um
ambiente específico; escreva qual, ou ela vira folclore.

**Janela real medida neste deploy (2026-09-10) — primeira vez que foi cronometrada.**
Amostragem de `/health` a cada ~2,2 s, do push até o SHA novo responder:

| momento | relógio |
|---|---|
| `git push` (`dbd1fd0..2982a77`) | 17:01:07 |
| último 200 no SHA velho | 17:03:00 |
| **primeiro 502** (serviço reiniciando) | **17:03:02** |
| **primeiro 200 já no SHA novo** | **17:03:09** |

- **Janela de 502: ~7 s** (3 amostras consecutivas de 502; com granularidade de 2,2 s, o
  intervalo honesto é **entre ~5 e ~9 s**).
- **Push → no ar: 2 min 02 s** — bate com o timer de auto-update de 2 min.
- `/health` no SHA novo: `{"ok":true,"versao":"2982a77","db_ok":true,"engine_carregado":true}`.

**Segunda medição, no deploy seguinte (`2982a77..294dac2`, só documento):** push 17:05:17,
primeiro 502 às 17:07:10 (**1 amostra só**), SHA novo às 17:07:13 → **janela ~3 s**
(entre ~1 e ~5 s), push → no ar em **1 min 56 s**.

**Terceira e quarta medições (mesmo script):**

| deploy | o que mudou | primeiro 502 → SHA novo | janela | push → no ar |
|---|---|---|---|---|
| `2982a77` | código (startup) | 17:03:02 → 17:03:09 | ~7 s (3 amostras) | 2 min 02 s |
| `294dac2` | só documento | 17:07:10 → 17:07:13 | ~3 s (1 amostra) | 1 min 56 s |
| `668db82` | só documento | 17:09:13 → 17:09:16 | ~3 s (1 amostra) | 51 s |
| `9266093` | código (limiar, ADR-0034) | 13:30:21 → 13:30:31 | **~10 s** (4 amostras) | 56 s |
| `c188e60` | só documento | 13:42:09 → 13:42:13 | ~4 s | — |
| `8666799` | código + tabela nova (ADR-0037) | 11:20:25 → 11:20:37 | **~12 s** — acima da faixa anterior | 28 s |

**Atualizado em 2026-09-21 com seis medições: faixa de ~3 a ~12 s.** O deploy de `8666799`
passou do teto que estava documentado (10 s). Os três mais longos são os que mexeram em
código; com n=6 isso **ainda não é prova de causa**, mas já é padrão que vale olhar.

**Conclusão com as quatro:** a janela real fica na faixa de **~3 a ~10 s** (a amostragem é
de ~2,2 s, então cada número tem essa incerteza). O push leva **de ~1 a ~2 min** até o ar,
conforme o ponto do timer do systemd em que ele cai. Os dois deploys que mexeram em código
foram os mais longos. Isso é coerente com o serviço demorar mais para subir, mas com n=4
**não é prova de causa**. O "~25 s" antigo continua descartado. Refaça a conta com
`infra/medir-janela-deploy.sh`, principalmente em deploy que mude dependência.

**Isto corrige um número que o projeto vinha repetindo.** `BLUEPRINT.md` §5/§7 e
`docs/TESTES.md` diziam "~25 s de 502" — uma **estimativa nunca medida**. O valor real
neste deploy foi ~3× menor. Ressalva honesta: é **uma** medição, de um deploy que só
mexeu em código de startup e documento; um deploy que mude dependência, ou que caia num
momento de carga, pode demorar mais. Reproduzir em qualquer deploy futuro:

```bash
bash infra/medir-janela-deploy.sh <sha-esperado>   # rodar ANTES do push, em outro terminal
```

---

## ADR-0034 — Limiar de entrega 0,25 → 0,40, e selfie pelo MAIOR rosto

**Data:** 2026-09-11 · **Estado:** aceita · **Evidência:** `docs/BENCHMARKS.md`, seção
"Limiar de ENTREGA — selfie × fotos do mesmo evento"

**Contexto.** O `THRESH = 0.25` vinha de uma validação em rostos de benchmark ("iguais
~0,61, diferentes ~0,01"). Medido em fotos de festa de verdade, não se sustentou. E há um
agravante estrutural: a foto é entregue se **qualquer** rosto dela passar do limiar, então
numa foto com 5 a 16 rostos o risco de um estranho parecido se acumula. Nenhum evento real
usou o Fóton ainda (dono, 2026-09-11) — por isso não houve vítima. O defeito era latente,
não teórico.

**Regra do dono que decide o lado da troca (2026-09-11):** *foto na pessoa errada é pior
que foto perdida.* Além de constranger, foto de alguém no celular de um estranho é dado
pessoal indo para quem não devia (LGPD).

**Decisão.**
1. `THRESH` passa de **0,25 para 0,40** (`rig.py`), valendo nos dois sentidos da entrega:
   foto nova × convidados já cadastrados (`/ingest`, câmera/FTP) e selfie nova × fotos
   existentes (`/selfie`).
2. `detect_embed` devolve os rostos do **maior para o menor**. O `/selfie` registra
   `faces[0]` como o convidado, e o detector ordena por confiança: em 82% das fotos de festa
   com 2+ pessoas, o primeiro não era o maior.

**O que os números dizem (resumo; o detalhe está no BENCHMARKS):**
- Impostor rosto a rosto, sem rótulo (n=736): **3,26%** acima de 0,25 → **0,14%** acima de 0,40.
- Caso real rotulado (4 selfies frontais × fotos do mesmo evento): em 0,25, 1 foto errada
  de 22; em 0,40, **0 erradas**, e 1 certa perdida de 43 (perfil no escuro, 0,396).
- 0,45 perderia 16% das fotos certas, e 0,50 perderia 35%.

**Alternativas consideradas.**
- *0,35:* mantém a entrega errada observada (0,369). Rejeitada pela regra do dono.
- *0,38:* fica colado no grupo de impostores 0,363–0,378, sem margem. Rejeitada.
- *0,45 / 0,50:* custo de recall inaceitável (16% / 35%). O "~0,50" sugerido no BENCHMARKS
  de 01/09 foi medido rosto×rosto e está **superado**.
- *Cada rosto vai só para o convidado de maior score (argmax 1:N):* reduz entrega errada
  quando a pessoa certa também está cadastrada. **Adiada, não descartada:** exige decidir o
  que fazer com foto já entregue quando chega uma selfie que casa melhor. Já entregue não
  se "desentrega" (o convidado viu), e isso toca a ADR-0028. Merece ADR própria, com medição.
- *Limiar ajustável sem deploy (tabela `config`):* útil para calibrar no primeiro evento,
  mas é feature flag — fica para o item de flags do backlog.

**Consequências.**
- **Menos fotos entregues, de propósito.** Alguém de perfil, no escuro ou muito ao fundo
  pode não receber uma foto em que aparece. Na amostra, foi 1 de 43.
- **Nada retroativo.** Matches já gravados com 0,25 continuam como estão (não se reprocessa
  foto entregue — ADR-0028). Vale para foto e selfie **novas** a partir do deploy. O álbum
  permanente do GLAMON mantém o que já tinha.
- Não muda contrato, rota, schema nem tela.
- O limiar do **reencontro por selfie** (item 3 do backlog, selfie × selfie entre dias) é
  outro uso e **continua sem decisão**. Esta ADR trata só da entrega dentro do evento.

**Testes — seção [30] de `tests/test_autorizacao.py`, pelas rotas reais.** Um detector
dublado devolve vetores com cosseno controlado contra a selfie: 6 checagens (limiar
travado em 0,40; foto a 0,30 não entregue; foto a 0,45 entregue; os dois sentidos; selfie
pelo maior rosto). **Prova do vermelho:** contra o `rig.py` anterior, **4 das 6 falham** —
cada falha é o defeito real (foto de 0,30 entregue nos dois sentidos; selfie registrando o
rosto de trás; limiar 0,25). As 2 que passam nos dois são a guarda de recall (0,45 tem que
continuar chegando).

**O que ainda é `UNKNOWN — REQUIRES EXPERIMENT`:** taxa de acerto e de erro em 0,40 num
evento real, com dezenas de convidados sem parentesco e selfie de câmera frontal. O
primeiro evento real deve medir as duas taxas: fotos erradas reportadas e fotos em que a
pessoa aparece mas não recebeu.

**Rollback:** `git revert <este commit> && git push origin main` — volta ao 0,25 e à ordem
do detector. Matches feitos nesse meio-tempo continuam gravados.

---

## ADR-0035 — Auditoria da entrega: por que ESTA foto foi para ESTA pessoa

**Data:** 2026-09-12 · **Estado:** aceita · **Vale para todos os modos** (fotógrafa,
empresa e a futura Fiesta), não só para a Fiesta

**O que estava faltando.** A tabela `match` guardava `(guest_id, photo_id)` e mais nada.
A entrega acontecia e **a razão dela se perdia no mesmo instante**. Isso deixava duas
perguntas sem resposta possível:

1. A do dia seguinte, feita por um cliente: *"entregaram uma foto minha para outra pessoa
   — por quê?"* A resposta honesta era "não dá para saber".
2. A da calibragem: a ADR-0034 acabou de trocar o limiar de 0,25 para 0,40 e deixou
   registrado que a validação em **evento real** continua `UNKNOWN`. Sem guardar o score,
   o primeiro evento real **não mediria nada** — passaria e não deixaria dado. Pior: as
   entregas já gravadas não dizem se foram decididas no 0,25 ou no 0,40.

**Decisão.** A entrega passa a guardar a razão junto com ela. Cinco colunas em `match`:

| coluna | o que é |
|---|---|
| `score` | a **maior** similaridade entre a selfie e os rostos daquela foto |
| `limiar` | o `THRESH` vigente **no instante da decisão** — por isso a entrega continua explicável depois de o limiar mudar |
| `modelo` | o pacote de reconhecimento (`buffalo_s`) — trocar de modelo muda a escala do score |
| `via` | quem chegou depois: `ingest` (a foto) ou `selfie` (o convidado) |
| `ts` | quando foi decidido (o `match` não tinha tempo próprio) |

Leitura por `GET /admin/entregas?event=CODE`: a lista e um resumo (mínimo, mediana e
máximo dos scores, e quantas entregas são anteriores a esta ADR).

**Detalhes que a implementação fixa (e os testes travam):**
- **O score é o MAIOR rosto da foto.** O código trocou `any(...)` por `max(...)`; o pior
  caso do `any` já percorria todos os rostos, então não há custo novo relevante.
- **A primeira decisão fica.** O `INSERT OR IGNORE` foi mantido: se a foto já tinha sido
  entregue àquela pessoa, o score da primeira vez não é reescrito — é ele que explica.
- **Entrega antiga continua legível**, com as colunas em `NULL`, e o resumo a conta
  separadamente como "sem razão registrada". `NULL` aqui significa *"entregue antes disto
  existir"*, e é honesto: não dá para saber o limiar daquela decisão.

**LGPD.** O score é número derivado de comparação biométrica que **já acontecia** — não é
biometria nova nem PII: `guest_id` é id aleatório, sem nome nem contato. Herda a retenção
existente sem código novo: `apagar_dados_do_convidado()` (direito de exclusão, Art. 18) e
`expirar()` (retenção automática) **já apagam as linhas de `match`** do convidado e das
fotos vencidas — conferido, e agora travado por teste. A rota é de admin porque cruza
convidado com foto de qualquer evento.

**Prova (rodada e lida, 2026-09-12):**
- **Suíte: 367 checagens verdes** (eram 352), com **15 novas** na seção [31].
- **Prova do vermelho:** contra o código de produção, a seção [31] nem roda — `store` não
  tem `entregas_de`. A funcionalidade testada não existia.
- **Migração sobre banco criado pelo código ANTIGO** (o caso da produção): as 5 colunas
  entram, a entrega antiga sobrevive com `NULL` e a nova grava tudo.
- **Custo da migração: 2,3 ms** num banco com **50.000 entregas** — `ALTER ADD COLUMN` no
  SQLite é metadado, não reescreve tabela (mesmo resultado da migração do `photo.sha`).
- **Ponta a ponta com o modelo real** (uvicorn + buffalo_s + fotos reais): selfie de uma
  convidada + foto de grupo de 6 rostos em que ela aparece → entregue com
  **score 0,655 · limiar 0,40 · via `ingest`**; uma segunda convidada chegando **depois**
  da foto → **0,677 · via `selfie`**. A auditoria explicou as duas.

**Consequências.**
- O primeiro evento real vira, sozinho, o experimento que a ADR-0034 pediu: dá para ver a
  distribuição dos scores entregues e decidir se 0,40 está apertado ou frouxo, **com dado
  do evento**, não com foto de teste.
- Nenhuma mudança de comportamento visível: mesma entrega, mesma regra, mesma tela.
- Não guarda score de quem **não** foi entregue (o quase-match). Ficou de fora de
  propósito: seria uma linha por par (convidado × foto) e cresce como produto, num banco
  que já é o gargalo (IDEIAS-V2 A.0). Se a calibragem precisar do lado de baixo, a hora de
  decidir é depois do R2.

**Rollback:** `git revert`. As colunas ficam no banco (inofensivas, `NULL` para o código
antigo) e o `salva_match` volta a gravar só o par.

---

## ADR-0036 — Crianças na Foto'n Fiesta: a criança não é usuária, o responsável é

**Data:** 2026-09-12 · **Estado: desenho aceito, aplicação ADIADA no mesmo dia.** A v1 da
Fiesta **não registra criança** — vale para maiores. O desenho abaixo fica pronto e volta
quando houver parecer jurídico. **A ADR-0029 segue valendo integralmente por enquanto**,
nos três modos.

> **Como isto mudou duas vezes em 12/09/2026, e por que o registro fica assim.**
> De manhã o dono decidiu incluir crianças, e este ADR foi escrito com o desenho completo.
> À tarde, depois de uma revisão externa apontar que a regra aceita (valer a declaração do
> adulto acompanhante) é **mais larga que o art. 14 §1**, que fala em *pais ou responsável
> legal*, ele voltou atrás: *"por enquanto vamos deixar o Fóton para maiores"*.
> **Não apaguei a primeira decisão**: uma ADR serve para mostrar o caminho, inclusive
> quando ele volta. E a segunda decisão está certa — o desenho técnico estava na frente da
> validação jurídica, e a correção é a validação vir antes, não o código andar assim.
>
> **O que "para maiores" NÃO significa:** que nenhum dado de criança seja tocado. Criança
> aparece em foto de festa, e o motor vetoriza **todo rosto de toda foto** para saber a
> quem entregar — como já faz hoje. O que a v1 não tem é o **registro da criança como
> destinatária**. A frase honesta para contrato e venda: *o Fóton não cadastra menores;
> rosto de menor que apareça numa foto é tratado como qualquer rosto não cadastrado, com a
> mesma retenção curta, e nunca vira destinatário.* Dizer "não processa criança" seria
> mentira.

**A decisão do dono (2026-09-12).** *"Crianças na Fiesta pode, e será seguro para elas.
Outros apps já fazem isso fora do Brasil, vamos adaptar de alguma forma."*

**O que foi verificado antes de aceitar (2026-09-12).** A premissa está certa, mas só na
metade que importa:
- Quem faz isso com criança de forma legítima lá fora são as **plataformas de foto
  escolar** (pixevety, Vidigami, Capturely, Lenzeit), e o modelo é sempre **opt-in do
  responsável**. A atualização da **COPPA de 2025** passou a listar **molde facial** como
  dado pessoal de forma explícita.
- Quem agrupou rosto **sem pedir** foi processado: Google Fotos (**US$ 100 milhões**,
  BIPA/Illinois), Apple Fotos (ação que cita **menores** nominalmente), TikTok (US$ 92
  milhões), Photomyne. Nova York mantém **moratória** de reconhecimento facial em escolas.
- **Não há caso de sucesso do modelo "processa a criança e resolve depois".**
- No Brasil a exigência é escrita: **LGPD art. 14 §1** — consentimento **específico e em
  destaque** de ao menos um dos pais ou responsável, com *"todos os esforços razoáveis"*
  de verificação; o caput manda tratar no **melhor interesse** da criança. A lei separa
  **criança** (até 12) de **adolescente** (12–18); a exigência escrita de consentimento do
  responsável é para criança, e aqui trataremos os dois de forma conservadora.

**Decisão de desenho — sete regras (detalhe em `docs/FIESTA.md` §6.2):**
1. A criança **não faz selfie, não tem sessão, não tem galeria** e não recebe nada no
   celular dela.
2. Quem registra é **o adulto que está com a criança**, já participante identificado (fez a
   própria selfie): foto da criança + **cláusula em destaque, separada do resto** +
   declaração de responsabilidade por ela naquele evento. **Vale a declaração de quem está
   com ela** (decisão do dono, 2026-09-12) — não só de pai, mãe ou responsável legal —
   porque no Brasil a criança chega com a tia, a avó ou a madrinha, e o desenho estrito
   deixaria de fora o caso mais comum. **É a leitura mais larga que este projeto faz da
   lei**, e por isso vira o ponto jurídico central: o art. 14 §1 fala em *pais ou
   responsável legal*. Atenuantes que ficam no desenho: declaração explícita e em destaque,
   **registro de quem declarou, quando e sob qual texto**, biometria que morre com o evento
   e remoção a qualquer momento.
3. As fotos da criança caem na **galeria do responsável**, rotuladas por apelido.
4. **Biometria de menor nunca é permanente:** morre com o evento, e a isenção de retenção
   do modo álbum (`ret_bio_dias = 0`, ADR-0021) fica **proibida** para quem tem
   responsável registrado. É a única regra que exige trava nova no código de retenção,
   porque hoje a isenção é **por conta**, não por pessoa.
5. Criança **nunca** aparece no telão (v2), em nenhuma configuração.
6. O responsável **apaga tudo quando quiser** (art. 18 em nome dela).
7. Detectar um rosto numa foto **não é** transformar a pessoa em destinatária. Para
   criança, virar destinatária depende do passo 2.

**O que esta ADR NÃO autoriza dizer:**
- Que o filtro de conteúdo protege menores. Ele **não detecta idade** — separa parte do
  corpo (ADR de moderação, futura).
- Que faremos estimativa de idade por imagem "para proteger": seria **mais** tratamento
  biométrico, impreciso, criando um problema para resolver outro.

**Pendente, e é bloqueio de lançamento (não de código):** parecer jurídico sobre (a) se a
verificação do passo 2 satisfaz os "esforços razoáveis" do art. 14 §1 numa festa; (b)
adendo Fiesta ao contrato do organizador; (c) texto da cláusula em destaque; (d) base
legal do rosto detectado e não registrado. Lista em `docs/FIESTA.md` §6.4.

**Fechado no mesmo dia:** criança que chega sem o responsável legal — **vale a declaração
de quem está com ela** (ver regra 2). Junto vieram outras três decisões do dono que tocam a
Fiesta: só a dona libera foto retida; a foto enviada é **assinada pelo apelido** de quem
enviou; e quem sai da festa **deixa as fotos**, perdendo só a própria galeria — com a
assinatura virando anônima, porque quem pediu para sair não continua estampado nas fotos.

**Consequências.** O risco muda de lugar: deixa de ser *"e se aparecer criança?"* e passa
a ser *"o consentimento do responsável se sustenta?"*. Em troca, a Fiesta deixa de ter um
buraco que a realidade abriria de qualquer jeito — numa festa, criança aparece.

---

## ADR-0037 — "Não sou eu": o convidado corrige o reconhecimento (e dois defeitos antigos de exclusão)

**Data:** 2026-09-21 · **Estado:** aceita · **Vale para todos os modos**

**Contexto.** Decisão do dono em 2026-09-21: **foco na fotógrafa primeiro** — a Fiesta
segue em trilho paralelo de ADR e medição, sem data. Na ordem aprovada, este é o primeiro
item que mexe no produto. Duas razões para ele vir antes dos outros:
1. **Para o convidado:** a pior falha do piloto é foto de um estranho chegando no celular
   dele (ADR-0034). Até aqui ele não tinha o que fazer além de sair do evento inteiro.
2. **Para o limiar:** o 0,40 da ADR-0034 foi escolhido com foto de teste, e a validação em
   evento real ficou `UNKNOWN`. Com a auditoria da ADR-0035, **cada toque neste botão
   registra o score exato em que o reconhecimento errou num evento de verdade.** É o único
   dado de falso positivo real que o Fóton pode ter — e ele passa a coletá-lo sozinho.

**Declaração antes do código (regra da casa):**

| | |
|---|---|
| **Entidade** | tabela nova `rejeicao(guest_id, photo_id, score, limiar, modelo, via, ts_entrega, ts)`, chave `(guest_id, photo_id)`. Guarda a entrega recusada **com a razão dela**, copiada de `match` |
| **Migração** | `CREATE TABLE IF NOT EXISTS`, aditiva. Nada existente muda de significado |
| **Regra estrutural** | **entrega recusada nunca volta.** A trava fica em `salva_match` (`INSERT … WHERE NOT EXISTS rejeicao`), e não na tela — vale para qualquer caminho que decida entrega, hoje e amanhã (reencontro, reprocessamento) |
| **LGPD** | o score deriva de comparação biométrica → a recusa **morre com o convidado**: exclusão do titular, expiração da biometria e da foto, apagar foto, apagar evento e zerar dados |
| **Autorização** | pelo `guest_id`, como `/feed` e `/convidado/excluir` (modelo legado; a Fiesta usa token — invariante 3). Pior dano de um id vazado: tirar fotos da galeria do dono dele, que continuam em **Todas** |
| **Rollback** | `git revert`; a tabela fica inerte e o `salva_match` volta a ignorá-la |

**Decisão — o que o convidado vê.** Na foto aberta, **só na aba Minhas**, um botão "Não sou
eu" no canto superior esquerdo — oposto ao fechar e longe de Salvar e Compartilhar, porque
é correção, não ação principal. **Dois toques:** o primeiro arma e explica ("Tirar da minha
galeria?"), o segundo confirma; desarma sozinho em 4 s ou ao trocar de foto. **Sem
`confirm()`**: diálogo do navegador não é confiável no PWA do Android (BLUEPRINT §7). A foto
só sai da tela **depois** de o servidor confirmar. Aviso final: *"Tirada da sua galeria. Ela
continua em Todas."*

**O que o admin vê.** `/admin/entregas` passa a trazer `recusadas` e a lista `recusas`, com o
score de cada uma, ao lado das entregas que ficaram — é para isso que o dado existe:
comparar onde o reconhecimento erra com onde ele acerta.

### Dois defeitos antigos, encontrados no caminho e corrigidos junto

Ambos em código de exclusão que esta ADR precisava tocar. **Ambos reproduzidos com o
código de produção antes da correção** — não são hipótese.

**1. Apagar um evento deixava as entregas dele órfãs no banco, para sempre.** `apaga_evento`
apagava os convidados **antes** das entregas, e buscava as entregas por uma subconsulta
*nos convidados que acabara de apagar* — a subconsulta voltava vazia e nada era apagado. A
expiração também não pegava essas linhas, porque procura pelo convidado. Desde a ADR-0035 a
entrega carrega o score, derivado de biometria. Reprodução com o `store.py` de produção:
evento e convidado apagados, entrega `('g1','p1', 0.7)` ainda no banco.
*Correção:* primeiro o que depende, depois a base — e pelos dois lados (convidado do evento
**ou** foto do evento). **Não limpa o que já ficou órfão em produção:** isso exige tocar o
banco de produção e é decisão separada (abaixo).

**2. A dona do evento A apagava os rostos e as entregas de uma foto do evento B.** A rota
`/photo/delete` autoriza pelo evento **informado**, e `apaga_foto` apagava rostos e entregas
**pelo id da foto**, sem conferir de que evento ela era. O id da foto é público — está na
URL da imagem, visível para qualquer um com o QR. Reprodução com o código de produção: a
foto de B continuou, com **0 rostos e 0 entregas** — sumiu da galeria de todo mundo e nunca
mais casaria com ninguém. *Correção:* se a foto não é do evento informado, nada é apagado.

**Prova (rodada e lida, 2026-09-21):**
- **Suíte: 389 verdes** (eram 367): **15** na seção [32] do contrato e **7** na [6e] do front.
- **Prova do vermelho:** contra o código de produção, o contrato falha já na rota (405) e
  derruba a seção ao procurar `rejeicoes_de`; o front falha em 6 das 7. Os dois defeitos
  foram reproduzidos isoladamente contra o `store.py` de produção (acima).
- **Ponta a ponta com o modelo real** (uvicorn + buffalo_s + foto real de 6 rostos): entregue →
  "Não sou eu" → **sai da galeria dela e continua na festa** → o admin vê a recusa com
  **score 0,655, limiar 0,40, via `ingest`** (o mesmo valor medido para essa pessoa em 11/09).

**Consequências.**
- O primeiro evento real passa a medir o próprio limiar: **quantas recusas, em que score**.
- Uma recusa que esteja errada (a pessoa **era** ela) tira a foto só da galeria dela; a foto
  continua em Todas, de onde ela pode salvar. Não há "desfazer" nesta versão — YAGNI até
  alguém pedir.
- ~~**Em aberto:** as entregas que o defeito 1 já deixou órfãs em produção.~~
  **Resolvido em 2026-09-21, com autorização do dono** ("autorização dada pra apagar o que
  precisar"). Sem acesso SSH desta máquina (a chave da VM fica no Cloud Shell), a limpeza
  não foi feita à mão: **virou parte de `expirar()`**, que roda no boot e a cada 12 h. Remove
  `match` e `rejeicao` cujo convidado **ou** foto não existe, e `face` sem foto — embedding
  sem dono é biometria sem finalidade. **Não** remove `contact`: contato deixado de propósito
  vive mais que a biometria do convidado (segue a retenção das fotos), e sem convidado não
  é órfão. O próprio deploy limpa a produção, e qualquer órfão futuro some sozinho.
  - Devolve `orfaos` na contagem, e a thread loga
    `{"stage":"lgpd","acao":"expirou",...,"orfaos":N}` — **é aí que se lê quantos havia em
    produção** (log da VM, ou `POST /admin/expirar` com login de admin).
  - Custo medido num banco sintético de 5 mil convidados, 5 mil fotos, 15 mil rostos e ~50
    mil entregas: **92 ms** limpando 5,5 mil órfãos; **36 ms** sem nada a limpar. Na VM (1/8
    de OCPU) é `UNKNOWN`, mas roda na thread de limpeza, fora do caminho do boot e do request.
  - Teste [33]: planta órfãos ao lado de dado legítimo; o legítimo e o contato sobrevivem, os
    órfãos somem, e a segunda rodada não acha nada. **Vermelho** contra o `store.py` de
    produção: sobram `[2, 1, 1]`.


## ADR-0038 — Design system do Fóton: gramática Bauhaus comum, vitrine antes das telas

**Status:** ACEITA como direção (2026-09-21) — **valores visuais aguardando o "aprovo" do
dono na vitrine**. Nenhuma tela existente mudou.

**Contexto.** Ordem fechada pelo dono em 2026-09-21: (1) design system, (2) Fóton
redesenhado com ele, (3) Fiesta reaproveitando os mesmos componentes. Pediu para ver o
visual numa vitrine antes das telas. O app atual é escuro com dourado (ADR-0030); a
proposta de 12/09 (`docs/FIESTA-IMPLEMENTACAO.md` §5) definiu a gramática Bauhaus.

**Decisão.**
- **Onde mora:** `app/web/ds/foton.css` (tokens + componentes) e a vitrine em
  `app/web/ds/index.html` (servida em `/ds/`, `noindex`). Sem framework, sem build, sem
  dependência nova (espírito da ADR-0016). Fontes pelo Google Fonts, como o app já faz:
  **Jost** (mantida) e **Archivo** com eixo de largura (nova família, mesmo provedor).
- **Cor e forma são sintaxe:** círculo = pessoa/estado da foto, retângulo = foto/evento,
  linha = fila. Estados por forma (vazado, meio círculo, cheio, quadrado, diafragma), não
  só por cor. Só dois raios (0 e 50%), borda de 2 px, nenhuma sombra difusa.
- **Três perfis da ADR-0030 continuam trocando só a assinatura** (`--marca`): fotógrafa
  = cobalto, empresa = tinta, festa = coral. "Entregue" é o círculo cheio **na cor do
  perfil**.
- **Dois temas:** dia (papel branco) e **noite** (preto de verdade) — celular na pista
  escura não pode acender um branco na cara de ninguém.

**Números medidos (não os da proposta).** Contraste WCAG calculado: preto sobre coral
**6,08** (a proposta dizia ≈6,4); branco sobre cobalto **7,15** (dizia ≈7,5); coral como
texto sobre branco **3,45** → proibido; flash sobre branco **1,60** → só com contorno. No
tema noite, cobalto e alarme de dia caem abaixo de 3:1 sobre preto (2,94 e 3,57 como
texto) → tokens próprios: cobalto `#6F8BFF` (6,81) e alarme `#FF5A6A` (6,92), com texto
preto sobre eles.

**Duas armadilhas encontradas ao construir.**
1. **Cache:** `sw.js` guarda `.css` sem revalidar. CSS do sistema é sempre referenciado com
   versão no endereço (`foton.css?v=N`); sem isso, celular com o app instalado ficaria
   preso na primeira versão.
2. **QR invertido:** no tema noite o QR saiu branco sobre preto — muitos leitores falham
   com código invertido. Regra: **QR é sempre preto sobre branco**, em qualquer tema
   (`.qr-quadro`).

**Testes.** `tests/test_ds.py` (no `todos.sh`): recalcula 8 pares de contraste para 2
temas × 3 perfis direto do CSS; raios só 0/50%; nenhuma sombra com desfoque; coral nunca
como cor de texto; movimento reduzido; versão no endereço do CSS; QR fixo em preto/branco;
vitrine sem nenhuma `<img>` (fotos de exemplo são luzes desfocadas geradas em CSS — as
fotos de teste têm gente real e não vão para a web). Prova do vermelho embutida: cópias
estragadas (branco sobre coral, cinza claro, sombra de cartão) precisam reprovar, e
reprovam.

**Fica para depois, com ADR própria quando chegar a hora:** hospedar as fontes no próprio
Fóton (tira a requisição ao Google do celular do convidado); Playwright + axe-core para
acessibilidade automatizada (dependência nova, ~300 MB).

**Rollback.** Apagar `app/web/ds/` e `tests/test_ds.py`, e tirar `test_ds` do `todos.sh`.
Nada do app depende disto ainda.


## ADR-0039 — Esteira da pintura: o Higgsfield pinta, a alfândega decide o que entra

**Status:** ACEITA (2026-09-21). Método e plano em `docs/plans/2026-09-21-foton-que-cobra.md`;
manual do dono em `docs/PINTURA.md`.

**Contexto.** O dono arte-finaliza no Higgsfield o que o Claude constrói e devolve um pacote
com imagens, textos e às vezes patch de código — e isso vai acontecer em toda mudança
estética. Na GLAMON o ciclo sem controle custou caro: em 14/09 um patch inferido da tela
(sem o fonte) "corrigia" uma linha já corrigida reintroduzindo o defeito, e uma foto gerada
de uma pessoa real entrou como se fosse da casa; em 15/09 um deploy de outra cópia apagou
trabalho publicado.

**Decisão.** Uma esteira com alfândega (`infra/pintura.py`), sem dependência nova:
- **ida** monta o pacote com brief, a **constituição** (as regras do design system, ADR-0038)
  e a versão do código;
- **volta** classifica cada arquivo que retorna: **APROVADO**, **PENDENTE** ou
  **REPROVADO**. **PENDENTE não é aprovado**: o relatório só diz "pode integrar tudo" quando
  não há pendente nem reprovado, e o comando sai **0 / 3 / 1** para os três casos;
- as regras da constituição moram num lugar só (`tests/ds_regras.py`), usado pelo teste do
  design system e pela alfândega — a pintura é julgada pela mesma régua que o código.

**Regras, cada uma com teste** (`tests/test_pintura.py`):
imagem sem origem ou sem dizer se há pessoa → reprovado; **imagem gerada de pessoa real →
reprovado**; foto real de pessoa real → pendente (autorização de imagem); pessoa fictícia →
aprovado com rótulo de ilustrativa; arquivo fora do manifesto → reprovado; CSS que fere
contraste, raio ou sombra → reprovado; **patch que não aplica → reprovado, patch que aplica
→ pendente** (nunca aprovado sozinho); número em texto sem fonte → pendente.

**Limites da V1, escritos de propósito.**
1. **Volta plana:** subpasta é reprovada sem ser aberta, para nada passar sem ser visto.
2. **Números por checagem lexical e conservadora:** algarismo com unidade (s, min, %, R$,
   fotos, convidados, pessoas, x). Número por extenso escapa — há um teste que **trava esse
   limite**, para que uma melhoria futura mude o teste de propósito e não por acidente. O
   brief pede números sempre com algarismos.

**O que a esteira não faz.** Não publica, não aplica patch, não integra. Publicar continua
sendo só `git push` com a suíte verde e o `/health` batendo com o SHA.

**Prova do vermelho.** Com a regra "pessoa real gerada" desligada, o teste acusa 3 falhas
(veredito, código de saída e relatório); religada, verde.

**Rollback.** Apagar `infra/pintura.py` e `tests/test_pintura.py`, tirar `test_pintura` do
`todos.sh`; `tests/ds_regras.py` pode ficar (o `test_ds` usa).

**Atualização 2026-09-22 (dono aprovou):** a regra de privacidade da vitrine mudou de
"nenhuma imagem" para "imagem só com procedência". Primeira pintura real: 6 fotos de festa
(`seedream_v5_pro`, 18 créditos) em `app/web/ds/fotos/`, com `PROCEDENCIA.json` (cópia do
manifesto). Cinco têm pessoas **geradas** e uma só mãos: todas declaradas `ficticia`, nenhuma
como "sem pessoa". O `test_ds` passou a exigir: procedência para toda imagem publicada,
nenhuma `pessoa: real`, a página só usa imagem com procedência, e pessoa fictícia na página
obriga o rótulo "Fotos ilustrativas, geradas por IA". A troca foi feita **só** depois do
"aprovo" do dono, porque remover uma checagem de privacidade é decisão dele.

## ADR-0040 — O design system entra no app: @layer, portas de papel e a foto como faixa

**Status:** ACEITA (2026-09-22). Plano 3 da lista de 2026-09-22. Fecha dois pontos das
auditorias: "o app não segue o design system" e "o app depende de texto claro sobre foto".

**Contexto.** O app tem CSS próprio de ~600 linhas, escuro e dourado (ADR-0030). O design
system (ADR-0038) é branco/preto com cobalto. Reescrever o app inteiro de uma vez seria
arriscar a única coisa que já funciona em produção.

**Decisão 1 — como o sistema entra sem quebrar o que existe.** `app/web/index.html` carrega
`/ds/foton.css?v=3`. Todo o sistema vive em `@layer`, e **estilo sem camada vence estilo em
camada** — conferido no navegador antes de decidir:

```
.x { color: laranja }            /* sem camada */
@layer t { .x { color: azul } }  /* em camada  */
-> computed: laranja
```

Logo, as telas antigas continuam idênticas, e o sistema só age onde ninguém disputa. O
`<html>` ganhou `data-tema="noite" data-perfil="pro"` para os tokens resolverem.

**Consequência achada na prática:** o reset `button{border:none;background:none}`, sem
camada, apagava o componente `.porta`. Corrigido com
`button:not([class*="porta"]):not([class*="botao"])`. **Regra geral: reset do app não vale
para classe do sistema.**

**Decisão 2 — porta, o componente da escolha de papel.** Retângulo com nome e **o resultado
numa linha** ("Criar o evento, mostrar o QR e fotografar"), porque a auditoria mostrou que o
visitante precisava decodificar o produto antes de tocar. Só a principal leva a cor do
perfil. Documentada na vitrine.

**Decisão 3 — a foto vira faixa.** Era fundo de tela inteira e definia o contraste de tudo
o que estava por cima, variando a cada carregamento. Agora é uma faixa de 26vh com altura
declarada; texto e portas ficam sobre superfície do sistema, e a tela continua correta
**quando a foto não carrega** (a faixa fica na cor de espera).

**Números medidos no caminho (viewport de 375×812):**
- a animação que ampliava a foto empurrava o layout para 383 px de largura e criava rolagem
  lateral na home → removida (também contrariava "um movimento automático por tela");
- com a faixa de 38vh e a marca grande, a terceira porta terminava em **963 px** — fora da
  tela. Faixa em 26vh e marca menor: termina em **805 px**, dentro dos 812. Alvo de toque de
  cada porta: **72 px**.

**Crédito das fotos.** As fotos de demonstração (`app/web/assets/p01–p11`) são do Openverse,
em Creative Commons, e estavam no ar **sem atribuição**. A entrada agora traz o link para
`assets/CREDITS.txt`. Ressalva registrada: o CREDITS lista os arquivos como `e1…e12` e a
pasta tem `p01…p11` — **o mapa entre foto e autor se perdeu**; citar a lista inteira resolve
a atribuição, e duas das licenças são "compartilhe igual".

**Testes.** `test_front` [10]: o app carrega o DS com versão no endereço, o `<html>` declara
tema e perfil, a entrada usa três portas, cada uma com resultado, o reset não mata
componente do sistema e o crédito das fotos existe. `test_ds`: a porta está no CSS e
documentada na vitrine.

**Rollback.** Tirar o `<link>` do DS, voltar o reset de `button` e o bloco `#s-landing` do
CSS, e restaurar os três `.entry-card`. Nenhuma outra tela depende disto.

## ADR-0041 — Limites de entrada em /ingest e /selfie, e o fim do app velho

**Status:** ACEITA (2026-09-23). Plano de pré-requisitos da FIESTA-IMPLEMENTACAO §7 fase 1,
decisão L inclusa.

**Contexto.** A VM tem 1 GB de memória e 1/8 de OCPU. Até aqui:
- `/ingest` lia para a memória **qualquer arquivo**, de qualquer tamanho e tipo;
- `/selfie` **não tem login, por desenho** (o convidado não cria conta) e gastava ~1 s de CPU
  por chamada no reconhecimento — quem tivesse o código do evento podia martelar;
- `/artifact.html` servia uma cópia **antiga** do front (98 KB) em produção, sem dono.

**Decisão.**
1. **Tamanho:** foto até **20 MB**, selfie até **8 MB** → `413`. Folgado para o uso real (a R8
   entrega JPEG bem abaixo disso) e pequeno o bastante para a VM.
2. **Tipo:** vale a **assinatura dos bytes**, não o `content-type` — quem envia escolhe o
   cabeçalho. JPEG, PNG, WEBP, GIF, BMP, TIFF e HEIC passam; o resto → `415`.
3. **Freio na selfie:** **20 por IP a cada 10 minutos** → `429`. Um convidado real tira uma ou
   duas; vinte é folga para wi-fi de salão com NAT, onde muita gente compartilha o mesmo IP.
   Mesmo padrão em memória do freio de login que já existia.
4. **`artifact.html` removido**, com teste que recusa qualquer outro `.html` solto em
   `app/web/`.

**O que NÃO foi feito, de propósito.** Não há freio em `/ingest`: ele exige login de
fotógrafa, e limitar quem está trabalhando numa festa seria pior que o risco. Não há limite
por evento, só por IP — limitar por evento puniria a festa inteira atrás do mesmo NAT.

**Testes.** `test_autorizacao` [35]: acima do limite → 413 (foto e selfie); não-imagem → 415;
foto normal continua entrando; as 20 primeiras selfies passam e a seguinte → 429. `test_front`
[12]: `artifact.html` não existe e nenhum outro `.html` solto em `app/web`.

**Rollback.** Tirar as chamadas de `_confere_arquivo`/`_freio_selfie` dos dois caminhos; o
`artifact.html` volta pelo git.

## ADR-0042 — Espera longa no feed: a foto aparece quando chega, não na próxima pergunta

**Status:** ACEITA (2026-09-23). Nasce de uma medição, não de uma opinião.

**Contexto.** `docs/BENCHMARKS.md` (2026-09-23) mediu **recebida → entregue** com fotos reais:
o servidor processa em **129 ms (p50)** e **158 ms (p95)**. Mas o app do convidado perguntava
a cada **2,5 s** (`startPolling`). Ou seja: **o processamento era ~1,5% do tempo que a pessoa
sentia** — o resto era esperar a próxima pergunta. Otimizar o reconhecimento não melhoraria
nada perceptível.

**Decisão.** `GET /feed/espera` segura a pergunta no servidor até haver foto nova, com teto de
**25 s**, e responde **no instante da entrega**. O app usa essa rota em vez do ciclo de 2,5 s.

- Um contador por evento (`_versao_evento`) sobe a cada `/ingest`; quem espera acorda.
- O cliente manda `desde=<versão que já viu>`; se o servidor reiniciou (contador zerado), a
  diferença faz a resposta voltar na hora — nada trava.
- **Leitura não cria evento** (mesma regra do `/feed`: celular com galeria aberta de evento
  apagado não pode ressuscitá-lo — já aconteceu em produção).

**Por que não "perguntar mais vezes".** Seria o caminho óbvio e o errado: perguntar a cada
1 s triplicaria a carga de uma VM de 1/8 de OCPU. A espera longa faz o contrário — **uma
pergunta por convidado em vez de 24 por minuto** — e ainda entrega mais rápido.

**Volta segura.** Se a rota não existir (servidor antigo) ou a rede der erro três vezes
seguidas, o app volta sozinho ao ciclo de 2,5 s. A galeria não pode depender de uma rota nova.

**Medido no teste de fumaça (uvicorn real, fotos reais, 2026-09-23):** a espera acordou
**3,10 s** e **3,13 s** depois de aberta — em ambos os casos o envio da foto aconteceu aos
3,0 s. Ou seja, **~0,1 s entre a foto chegar ao servidor e o convidado ter a resposta na
mão**, contra até 2,5 s antes. Na segunda, a foto certa foi entregue à convidada certa.

**Testes.** `test_autorizacao` [36]: volta na hora com a versão; sem novidade espera e
respeita o teto; com foto nova volta antes do teto, com a versão maior e a foto junto;
evento inexistente dá 404 sem criar nada; o teto é limitado pelo servidor.

**Rollback.** Tirar a rota e voltar `startPolling` para o `setInterval` de 2,5 s.

## ADR-0043 — Evento-demonstração: existe por 1 hora e some com tudo dentro

**Status:** ACEITA (2026-09-23). Duração de **1 hora** decidida pelo dono.

**Contexto.** A demonstração de mesa (método do Ateliê, §A.3) exige um evento que a pessoa
use de verdade — escaneia, tira selfie, recebe a foto — e que **não deixe rastro**. Achado ao
desenhar: a limpeza da LGPD roda a cada **12 horas**; um evento "de 1 hora" viveria até 13.

**Decisão de dado (declarada antes do código).**
- `event.expira_em REAL`; **`NULL` = sem prazo**, o comportamento de todo evento que já existe.
- Migração aditiva protegida (`ALTER TABLE ... ADD COLUMN`), sem preencher nada.
- `store.apaga_vencidos()` apaga os eventos vencidos **pela mesma cascata da exclusão manual**
  (foto, rosto, convidado, contato, entrega, recusa).
- Varredura própria **a cada 60 s**, só olhando eventos com prazo. Pior caso: 1h01.

**Rota.** `POST /evento/demo` (exige login): código de 4 letras **sem I nem O** — confundem com
1 e 0 no cartaz —, nome "Demonstração", marca da fotógrafa, `expira_em = agora + 3600`.

**Transparência.** O convidado vê **antes da selfie**: "Demonstração: tudo o que acontece aqui
— selfie e fotos — se apaga às HH:MM". Consentimento sem essa informação não é informado.
O `/stats` passou a devolver `expira_em`. A demonstração vencida também some da lista local
do painel.

**Provado no servidor real (2026-09-23):** demonstração criada, o convidado via "faltam 60
min"; prazo vencido à mão no banco; **51 s depois** a varredura apagou sozinha (`/stats` →
404) e registrou `"acao":"demo-vencida","eventos":1`.

**Testes.** `test_autorizacao` [37]: 401 sem login; código de 4 letras; vence em 1 h; evento
normal não vence; o convidado vê o prazo; antes do prazo a varredura não apaga nada; vencida,
apaga **tudo** dentro dela e só ela; varrer de novo não acha nada. `test_front` [14].

**Rollback.** A coluna fica inofensiva (`NULL`); tirar a rota, a varredura e o botão.

## ADR-0044 — O reconhecimento vê a foto original; o filtro e a marca vêm depois

**Status:** ACEITA (2026-09-23). Decisão do dono: "os filtros entram depois, a não ser que
haja algum que notável e conhecidamente facilite o reconhecimento; se não houver,
simplifique". **Não há:** modelos como o ArcFace são treinados para ignorar variação de cor
e brilho. A melhora conhecida é outra — *detectar* rosto em foto muito escura —, um problema
de detecção a medir, não um filtro criativo. Por isso **o experimento do plano 5 não roda**.

**O defeito que isto achou.** `detect_embed` recebia a foto **já tratada**: com o look da
fotógrafa **e** com a marca d'água. O filtro mexia na cor que o detector compara, e a marca
no canto podia cobrir um rosto — nos três caminhos: envio pelo app, câmera por FTP e o teste
de foto do admin.

**Decisão.** `process_image` guarda uma **cópia limpa** — já reduzida, **antes** do look e da
marca — como array em memória, e o reconhecimento roda nela. A foto entregue continua com
look e marca. `detect_embed` aceita bytes (selfie) ou o array (foto do evento).

**Medido com o modelo real** (`tests/medir_entrega.py 40 4`, as mesmas 27 fotos):

| | antes | depois |
|---|---|---|
| processamento p50 | 129 ms | **115 ms** |
| processamento p95 | 158 ms | **129 ms** |
| entregas geradas | 18 | **18** |

Mais rápido porque o detector deixou de decodificar a foto uma segunda vez; mesmas entregas.

**Achado sobre os próprios testes.** `test_autorizacao` troca o `cv2` por um dublê que devolve
**preto 10×10**. A primeira versão do teste de marca d'água passava no código errado porque
olhava para esse quadro preto. O teste agora exige que o detector veja **a foto de verdade
(400×300)** antes de acreditar nas outras checagens.

**Filtros com nome (plano 8):** já existem como *looks* — `quente`, `frio`, `filme`, `vivo`,
`pb` (ADR-0028). O plano 8 encolhe a, no máximo, renomear ou acrescentar looks.

**Testes.** `test_autorizacao` [38]: o detector vê a foto real, **em cor** mesmo com o look
preto e branco ligado, **sem marca d'água em lugar nenhum**; o convidado recebe **com** o look.

**Rollback.** Voltar `detect_embed(treated)` nos três caminhos.

## ADR-0045 — Foto de referência (`photo.oculta`): chega para a pessoa, não entra no álbum

**Status:** ACEITA (2026-09-23). Backlog item 7 do BLUEPRINT; desenho em `docs/PRODUTO.md` §3b.

**Contexto.** O roteiro de abordagem na porta da festa (ideia do dono, 2026-08-30): *"posso
tirar uma foto sua?"* → selfie pelo QR → *"suas fotos já estão no seu celular"*. O motor já
fazia isso; faltava a foto da abordagem **não poluir "Todas da festa"**.

**Interpretação escolhida (e reversível numa linha).** A foto de referência **chega para a
própria pessoa** — é justamente o momento mágico do roteiro —, mas **não aparece em "Todas
da festa"** nem no contador público. A dona do evento a vê, marcada. Se o dono preferir que
ela suma também para a própria pessoa, basta excluí-la de `matches_de`.

**Dado (declarado antes do código).** `photo.oculta INTEGER DEFAULT 0` — 0 é toda foto que já
existe; migração aditiva; retenção igual à das outras fotos.

**Rotas.** `/ingest` aceita `referencia=true` (a câmera por FTP nunca manda referência).
`/photos` só inclui as ocultas para a **dona** do evento, com `"oculta": true`; para o
convidado e para qualquer outra conta, não inclui. `/stats` conta só as visíveis.

**App.** No evento, um bloco "Foto de referência — o roteiro da porta" com o script de 15
segundos e o botão da câmera. Sobe **direto, sem a fila offline**: a pessoa está na frente, e
sem rede o certo é dizer na hora, não subir depois.

**Testes.** `test_autorizacao` [39]: a normal aparece em "Todas", a de referência não; a dona
vê a de referência marcada, outra fotógrafa não; a pessoa recebe a própria; o contador público
não conta a de referência; foto normal nasce visível. `test_front` [15].

**Rollback.** A coluna fica inofensiva (0); tirar o parâmetro e o bloco do painel.

---

## ADR-0046 | Instrumentação da cadeia por trecho (P1): servidor rápido não é produto rápido

**Data:** 2026-09-28 · **Estado:** declarada antes do código (regra da casa) · **Pedido:** dono,
P1 do ciclo de prova de produto (`PRODUCT.md`, `docs/PILOTO-1.md`).

**Contexto.** Para a mesma foto, precisamos reconstruir `T0 disparo → T1 no celular → T2 envio
começa → T3 Fóton recebe → T4 pronta → T5 na tela do convidado`. Hoje só existem T3/T4
aproximados (`photo.criado`, `latency_ms` no log) e a decisão de entrega (`match.ts`), que
**não** é T5. Dois fatos do código mudam o desenho:
1. `reduzir()` recomprime no canvas toda foto > 1,5 MB (toda foto de câmera). Canvas não
   carrega EXIF nem a data do arquivo: **o servidor nunca vê o T0 nem o T1**. Os dois têm
   de ser lidos no aparelho, **antes** de reduzir.
2. O caminho "Compartilhar" (sw.js) guarda o blob e perde `lastModified` ao remontar o
   arquivo. É preciso levar a data junto do lote.

### 1-3. O que entra, o que representa, de onde vem o relógio

**Tabela nova `medida_foto`** (uma linha por foto; chave `photo_id`, o id que já existe):

| Coluna | Representa | Relógio / origem |
|---|---|---|
| `t0_exif` | disparo, texto cru do EXIF `DateTimeOriginal` [+ `SubSecTimeOriginal`, `OffsetTimeOriginal`] | **câmera**, sem fuso: proxy, nunca verdade. Corrigido pela foto do relógio no relatório |
| `t0_fonte` | onde foi lido: `aparelho` (antes de reduzir) ou `servidor` (bytes recebidos) | |
| `camera` | `Make Model` do EXIF, até 64 caracteres (calibração é por câmera) | EXIF |
| `seq` | número do nome do arquivo da câmera (`IMG_1234.JPG` → 1234): buraco na sequência = perda provável | nome do arquivo; o nome em si **não** é guardado |
| `t1_arquivo` | **proxy** da chegada ao celular: `File.lastModified`. "Data do arquivo" e "chegou ao celular" podem não coincidir; fica proxy até ser validado no Android real (P2) | **celular**; se o navegador não souber, vira a hora da escolha (o relatório marca quando T1 ≈ T2) |
| `t_app` | a foto entrou no Fóton (gravada na fila do aparelho) | celular |
| `t2_envio` | começo da tentativa que deu certo | celular |
| `tentativa` | número dessa tentativa (1 = primeira) | celular |
| `via` | por onde entrou: `compartilhar`, `galeria`, `camera`, `fila`, `ftp` | celular / servidor |
| `relogio_ms`, `rtt_ms` | diferença servidor − celular e a incerteza (ida e volta) | medida com `/agora`, 3 pings, o de menor ida e volta |
| `t3_recebida` | upload terminou: entrada do `/ingest` (o multipart já foi lido) | **servidor** |
| `t4_pronta` | foto salva, entregas decididas e feed acordado | **servidor** |
| `duplicatas` | quantas vezes os mesmos bytes chegaram de novo depois | servidor |
| `criado` | quando a linha nasceu | servidor |

**Tabela nova `medida_tela`** (chave `guest_id` + `photo_id`: a **primeira** aparição):

| Coluna | Representa | Relógio / origem |
|---|---|---|
| `t5_tela` | a imagem **carregou** na aba "suas fotos", com a galeria na tela e a página visível. Se carregou com a página escondida, conta quando ela volta a ficar visível | **celular do convidado** |
| `relogio_ms`, `rtt_ms` | diferença servidor − celular do convidado | `/agora` |
| `t5_recebida` | quando o aviso chegou ao servidor (limite superior do T5) | servidor |
| `origem` | `ao_vivo` (chegou pelo feed com a galeria aberta), `selfie` (já existia quando ela entrou), `retorno` (reabriu depois) | celular |

**Coluna nova `event.aberturas`**: quantas sessões abriram a tela de entrada do evento. Com
`guest` dá o funil "abriu × fez selfie". Sem id nenhum: é um contador.

**Rotas novas:** `GET /agora` (hora do servidor, nada mais) · `POST /medida/tela` (só aceita
convidado do evento e foto **entregue** a ele) · `POST /medida/abriu` (não cria evento) ·
`GET /medidas?event=` (dona do evento ou admin): exporta a cadeia em JSON para o relatório.
`/ingest` passa a aceitar campos **opcionais** `m_*`; sem eles, faz exatamente o que fazia.

**Página nova `relogio.html`**: relógio grande sincronizado com o servidor (décimos), para a
foto de calibração da câmera.

**O que não é T5, e fica escrito para ninguém "arrumar" depois:** `match.ts` é a hora em que
o servidor **decidiu** entregar. `t5_recebida` é quando o aviso chegou. Nenhum dos dois é
"apareceu na tela". Sem aviso do aparelho, T5 é **não observado**, e o relatório diz isso.
Limite conhecido: "carregou com a página visível" ≠ "a pessoa olhou".

### 4. Retenção
- As linhas morrem com a base, pelas cascatas que já existem: foto apagada, evento apagado
  (manual, demonstração vencida, conta excluída), expiração de fotos (90 dias), "zerar".
- `medida_tela` morre com o **convidado** (expiração da biometria, 7 dias por padrão, e o
  "apagar meus dados"): ela não vive mais que a pessoa.
- Teto de **30 dias** para as duas tabelas, pela varredura diária `expirar()`. Órfãs entram na
  varredura de órfãos. O que sobrevive a isso é só o agregado sem id, em `docs/BENCHMARKS.md`.

### 5. LGPD
- Nenhum dado pessoal novo: ids que já existem, horários, modelo da câmera (equipamento),
  número de sequência do arquivo. **Não se lê** GPS, número de série, nome do arquivo, selfie,
  embedding, URL, nome ou e-mail. Nada disto vai para log.
- O export troca o `guest_id` por apelido do próprio export (`c1`, `c2`...) e **não** traz
  contatos: senão a dona poderia ligar o nome de um convidado às fotos em que o rosto dele
  apareceu, um cruzamento que hoje o produto não oferece.
- O aviso de T5 é comportamento (a pessoa estava com a galeria aberta às tantas): por isso
  morre com o convidado e tem teto de 30 dias.

### 6. Migração
Aditiva: `CREATE TABLE IF NOT EXISTS` e `ALTER TABLE event ADD COLUMN aberturas` no padrão
`try/except` que o `store.conn()` já usa. Sem preenchimento retroativo: foto antiga aparece no
export como "não instrumentada", com nulos, e nunca com horário inventado.

### 7. Testes (antes do código)
`test_autorizacao` [40] e `test_front` [18]: cada trecho grava o seu horário; uma foto se
correlaciona do EXIF até a tela; duplicata não cria segunda cadeia; sem EXIF não há T0; sem
aviso não há T5 (e `match.ts` não vira T5); retenção (cascatas e teto de 30 dias); sem os
campos novos o `/ingest` responde igual; export sem `guest_id` e sem contato; o aparelho lê
o EXIF **antes** de reduzir; o compartilhar leva a data do arquivo.

### 8. Rollback
Reverter o commit. As tabelas e a coluna ficam inofensivas (ninguém lê); podem ser apagadas
com `DROP TABLE medida_foto; DROP TABLE medida_tela;`. Os avisos do aparelho são "dispara e
esquece": se a rota sumir, a galeria não percebe.

---

## ADR-0047 | P3: o risco de foto na pessoa errada é aceito no piloto, com proteção

**Data:** 2026-09-29 · **Estado:** decidida pelo dono (opção A); aviso e troca do link aprovados
pelo dono nas telas (celular e computador) em 2026-09-29 · **Pedido:** portão P3 de `docs/PILOTO-1.md`.

**Contexto.** O limiar de entrega 0,40 (ADR-0034) foi escolhido com 4 selfies rotuladas, de
um mesmo círculo social. Nelas: 0 de 22 fotos erradas, 1 de 43 certas perdida. Entre rostos
de pessoas diferentes, 1 em 736 passou de 0,40. Num evento de 100 convidados o sistema faz
mais de cem mil comparações; com essa amostra, a conta vai de poucas a centenas de fotos
erradas por evento (DEDUÇÃO, intervalo largo demais para decidir). A taxa real em escala é
`UNKNOWN — REQUIRES EXPERIMENT` (`PRODUCT.md`, UNKNOWN 2).

**Opções apresentadas ao dono.**
- **A) Aceitar no piloto, com proteção**, e deixar o próprio evento ser a medição maior.
- **B) Medir antes numa base maior:** fotos de vários eventos reais rotuladas por quem conhece
  os convidados, com autorização das pessoas fotografadas (dado biométrico). Semanas de
  atraso, e ainda longe dos milhares de rostos de um evento grande.

**Decisão: A**, com quatro condições, todas obrigatórias:
1. **Evento pequeno** no piloto: 30 a 50 convidados.
2. **Convidado avisado** na galeria (aba "Minhas fotos"), quando a primeira foto chega: o
   reconhecimento pode errar e o "Não sou eu" corrige. Único item a construir.
3. **"Não sou eu" à vista** (ADR-0037, já no ar): cada toque grava o score do erro.
4. **Revisão depois do evento** pelo Claude, em `/admin/entregas`: toda entrega entre 0,40 e
   0,50 e toda recusa, com o resultado em `docs/BENCHMARKS.md`.

**Os dois "Não sou eu" (achado na tela, aprovado pelo dono).** A galeria tinha também o link
"Não sou eu, tirar outra selfie", que refaz a selfie e **não grava erro nenhum**. Com o aviso
mandando tocar em "Não sou eu", o convidado tocaria nele e a foto errada não seria contada. O
link passou a "Nenhuma foto é sua? Tire outra selfie"; "Não sou eu" fica só para corrigir uma
foto. Travado em `test_front` [19].

**O que não muda.** O critério nº 1 do piloto continua "zero foto entregue à pessoa errada".
Uma recusa confirmada como erro real é **no-go**: conserta e repete. O limiar continua 0,40;
subir para 0,45 custaria 16% das fotos certas (BENCHMARKS, 2026-09-11) sem dado que o
justifique.

**Consequência.** O piloto passa a medir também a entrega errada, em escala maior que a
amostra de setembro. A revisão pós-evento entra no roteiro do piloto.

---

## ADR-0048 | Rodada de testes de 2026-12-21: evento não se toma pelo código, encerrar fecha a porta, arquivo com defeito sai da fila

**Data:** 2026-12-21 · **Estado:** proposta em PR, aguardando o dono aprovar as telas (celular e
computador) e fazer o merge · **Pedido:** dono, "faça a correção dos problemas mais sérios",
depois da primeira rodada de testes com Playwright (relatório na thread do projeto, 63 checagens,
código `b89d79f`).

**Contexto.** A rodada achou três defeitos sérios, todos reproduzidos numa cópia local com o
código que está no ar:
1. **Evento tomado pelo código do QR.** `POST /event` fazia `INSERT OR REPLACE` com o dono de
   quem chamava. Qualquer conta grátis que soubesse o código (está no QR na parede da festa)
   virava dona do evento e passava a ler nome e WhatsApp dos convidados em `/contatos`.
   Chamado sem sessão, deixava o evento sem dono.
2. **Encerrar não fechava nada.** O aviso que a fotógrafa confirma diz que o evento sai do ar
   para convidados novos, mas o servidor nunca olhava o `status`: convidado novo entrava e
   fazia a selfie depois de encerrado.
3. **Arquivo com defeito travava a fila do celular.** JPEG cortado no meio (Wi-Fi da câmera
   caindo durante a cópia) dava 500 no `/ingest`; arquivo que não é imagem dava 415. Nos dois
   casos o celular tentava de novo para sempre e mostrava "rede instável", com a rede boa.

E um quarto, achado nas telas: **6 fotos enviadas apareciam como 12** no painel. A retomada da
fila (que roda ao abrir o evento e quando a rede volta) pegava as fotos que o lote ainda estava
enviando. O servidor não duplicava (mesmo sha, mesma foto, ADR-0046), mas o contador e o feed
da fotógrafa contavam duas vezes.

**Decisões (mudam contratos):**
1. `POST /event` exige sessão (401 sem ela). Código que já é de outra conta: **409**, e o app
   gera outro código e tenta de novo. Mesmo dono, ou evento sem dono (criado pela selfie de
   um convidado que chegou antes): **atualiza** nome, data e marca, sem zerar status, fotos
   nem convidados. Nunca mais `REPLACE`.
2. **Encerrar fecha a porta no servidor.** `/selfie` em evento encerrado devolve **410**, antes
   de ler o arquivo ou checar consentimento. O que continua: quem já entrou vê e baixa a
   galeria, e a fotógrafa (pelo app ou pela câmera) ainda sobe foto, que chega a quem já
   entrou. Foto atrasada no cartão não pode se perder por causa do botão. Nova rota
   `POST /event/reopen`, só da dona, porque agora um toque errado no meio da festa tranca a
   porta de verdade. O app chama o servidor **antes** de marcar encerrado; se a chamada
   falha, nada muda na tela.
3. **Arquivo ilegível é 422** no `/ingest` (antes 500), com a mensagem "chegou incompleto ou
   corrompido". O app trata 413, 415 e 422 como recusa do arquivo: tira da fila e lista os
   nomes na caixa "Arquivo com defeito", até ela tocar em Entendi. 401, 403 e 404 continuam
   fora: aí o arquivo está bom. O caminho do FTP não muda (já registra e segue).
4. **Pedir nome e WhatsApp** passa a ser guardado: coluna `event.pede_contato` (padrão 1, que é
   o comportamento de antes para os eventos que já existem). A caixa vem marcada.
5. `/stats` devolve também `nome`, `status` e `pede_contato`. O nome do evento já aparece na
   tela de quem tem o QR; não é dado de convidado.
6. No app: ids da fila em envio ficam num conjunto que a retomada pula, e o painel nunca
   registra o mesmo `photo_id` duas vezes.

**O que fica de fora, de propósito.** `/selfie` continua criando o evento quando o código não
existe (o convidado pode chegar antes da fotógrafa). Encerrar não apaga nada: a retenção
segue a ADR-0005. O modo Empresa na tela inicial e o "10 s" do site ficam como estão até o
dono decidir.

**Prova.** `test_autorizacao` [41] a [43] (32 checagens novas), `test_front` [20] (roda o lote e
a retomada de verdade no Node; sem a correção, conta 7 fotos para 3), suíte completa verde.
Rodada Playwright das correções (`run5.js` nos arquivos do projeto): 13 de 13.
