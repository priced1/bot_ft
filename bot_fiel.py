import asyncio
import os
import platform
import random
import subprocess
import unicodedata
from datetime import datetime
from playwright.async_api import async_playwright

CONTAS = [
    {
        "id_conta": "BEATRIZ",
        "usuario": "51026059844",
        "senha": "Dud@010203",
        "auth_file": "auth_beatriz.json",
        "nome_alvo": "BEATRIZ CASADO",
        "id_checkbox": "#id_dependentes_2732160",
    },
    {
        "id_conta": "JHONATA",
        "usuario": "495.068.078-17",
        "senha": "Jhows020902@@",
        "auth_file": "auth_jhonata.json",
        "nome_alvo": "JHONATA SANTANA",
        "id_checkbox": "#id_dependentes_2785123",
    },
    {
        "id_conta": "ISABELLA",
        "usuario": "508.074.448-04",
        "senha": "Isana.01",
        "auth_file": "auth_isabella.json",
        "nome_alvo": "ISABELLA MOTA",
        "id_checkbox": "#id_dependentes_4499894",
    },
]

# Todos os setores mapeados para a opção SUPREMA (ordem de prioridade)
SETORES_SUPREMA = [
    "norte",
    "sul",
    "leste-inferior-central",
    "leste-inferior-lateral",
    "leste-superior-central",
    "leste-superior-lateral",
    "leste-superior-corner",
    "oeste-inferior-central",
    "oeste-inferior-lateral",
    "oeste-inferior-corner",
    "oeste-superior",
]


def normalizar_texto(texto):
    """Remove acentos, cedilhas e converte para maiúsculas."""
    if not texto:
        return ""
    nfkd = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in nfkd if not unicodedata.combining(c))
    return sem_acento.upper().strip()


def log(tag, mensagem):
    hora = datetime.now().strftime("%H:%M:%S")
    print(f"[{hora}] {tag} {mensagem}")


def tocar_alerta(titulo, mensagem, tipo="sucesso"):
    """Dispara alerta sonoro distinto e notificação nativa (Windows e Ubuntu/Linux)."""
    sistema = platform.system()
    try:
        if sistema == "Windows":
            import winsound
            if tipo == "sucesso":
                # 5 bipes agudos e rápidos (Ingresso Reservado)
                for _ in range(5):
                    winsound.Beep(1500, 250)
            elif tipo == "setor_liberado":
                # 2 bipes de atenção imediata (Setor Liberou)
                winsound.Beep(1100, 180)
                winsound.Beep(1400, 220)
            else:
                # 3 bipes graves e longos (Sessão Deslogada / Atenção)
                for _ in range(3):
                    winsound.Beep(550, 500)
        else:
            print("\a" * 3, end="", flush=True)
            if tipo == "sucesso":
                icone = "emblem-default"
                som_linux = "/usr/share/sounds/freedesktop/stereo/complete.oga"
                cmd_som = f"paplay '{som_linux}' && paplay '{som_linux}'"
            elif tipo == "setor_liberado":
                icone = "dialog-information"
                som_linux = "/usr/share/sounds/freedesktop/stereo/message-new-instant.oga"
                cmd_som = f"paplay '{som_linux}'"
            else:
                icone = "dialog-warning"
                som_linux = "/usr/share/sounds/freedesktop/stereo/dialog-warning.oga"
                cmd_som = f"paplay '{som_linux}' && paplay '{som_linux}'"

            subprocess.Popen(
                ["notify-send", "-u", "critical", "-i", icone, titulo, mensagem],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

            subprocess.Popen(
                ["bash", "-c", cmd_som],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    except Exception:
        print("\a" * 3, end="", flush=True)


async def preencher_e_enviar_login(page, conta, tag):
    """Preenche usuário, senha e clica no botão aguardando os scripts de segurança."""
    await page.evaluate("document.body.style.zoom = '75%'")
    await asyncio.sleep(2.5)  # Tempo essencial para o token anti-bot/CSRF inicializar

    campo_user = page.locator('input[name="username"]')
    await campo_user.wait_for(state="visible", timeout=8000)

    await campo_user.click()
    await campo_user.fill("")
    await campo_user.press_sequentially(conta["usuario"], delay=random.randint(55, 95))
    await asyncio.sleep(0.5)

    campo_pass = page.locator('input[name="password"]')
    await campo_pass.click()
    await campo_pass.fill("")
    await campo_pass.press_sequentially(conta["senha"], delay=random.randint(65, 105))
    await asyncio.sleep(1.2)

    botao_login = page.locator("#login-btn")
    await botao_login.wait_for(state="visible", timeout=5000)

    box = await botao_login.bounding_box()
    if box:
        await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=8)
    await asyncio.sleep(0.4)
    await botao_login.click()


async def executar_login(page, context, conta, tag):
    async def log_resposta_login(response):
        if any(k in response.url.lower() for k in ["login", "auth", "token", "session"]) and response.status >= 400:
            log(tag, f"🔍 [DEBUG REDE] URL: {response.url} | Status: {response.status}")

    page.on("response", log_resposta_login)

    log(tag, "Abrindo página de login...")
    await page.goto(
        "https://www.fieltorcedor.com.br/auth/login/",
        timeout=60000,
        wait_until="networkidle"
    )

    try:
        log(tag, "⚡ Preenchendo credenciais e clicando em 'ENTRAR COM FIEL'...")
        await preencher_e_enviar_login(page, conta, tag)
    except Exception as e:
        log(tag, f"⚠️ Aviso no preenchimento automático: {e}")

    log(tag, "Aguardando confirmação do login...")
    tentativas_retry = 0
    max_retries = 8

    while True:
        try:
            current_url = page.url.lower()
            campos_login = await page.locator('input[name="username"]').count()

            if campos_login > 0:
                alerta_erro = page.locator("text=/n[ãa]o foi poss[íi]vel validar a opera[çc][ãa]o/i").first

                if await alerta_erro.is_visible() and tentativas_retry < max_retries:
                    tentativas_retry += 1
                    log(
                        tag,
                        f"⚠️ Erro 'Não foi possível validar a operação'. "
                        f"Recarregando token e tentando novamente ({tentativas_retry}/{max_retries})..."
                    )
                    await page.reload(wait_until="networkidle", timeout=60000)
                    await preencher_e_enviar_login(page, conta, tag)
                else:
                    log(tag, "⏳ Ainda na tela de login...")
            else:
                botao_ingressos = page.locator('button.menu-item.ingressos')
                if (await botao_ingressos.count() > 0 and await botao_ingressos.is_visible()) or any(
                    termo in current_url for termo in ["minha-conta", "/ingressos/", "/jogos/"]
                ):
                    log(tag, "✅ Login confirmado!")
                    break
        except Exception:
            pass

        await asyncio.sleep(1.5)

    page.remove_listener("response", log_resposta_login)

    try:
        await context.storage_state(path=conta["auth_file"])
        log(tag, f"💾 Sessão salva em '{conta['auth_file']}'.")
    except Exception as e:
        log(tag, f"⚠️ Não foi possível salvar a sessão: {e}")


async def rodar_bot(browser, conta):
    tag = f"[{conta['id_conta']} - {conta['nome_alvo']}]"
    inicio_bot = datetime.now()

    try:
        sessao_salva = os.path.exists(conta["auth_file"])
        context_args = {
            "viewport": {"width": 1366, "height": 768},
            "locale": "pt-BR",
            "timezone_id": "America/Sao_Paulo",
        }
        if sessao_salva:
            context_args["storage_state"] = conta["auth_file"]

        context = await browser.new_context(**context_args)
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
        """)
        page = await context.new_page()

        precisa_logar = True
        if sessao_salva:
            log(tag, f"🔑 Sessão '{conta['auth_file']}' encontrada! Testando acesso direto em /jogos/...")
            await page.goto("https://www.fieltorcedor.com.br/jogos/", timeout=60000, wait_until="domcontentloaded")
            await asyncio.sleep(1.5)

            if "login" not in page.url.lower() and await page.locator('input[name="username"]').count() == 0:
                log(tag, "✅ Tela de login pulada com sucesso!")
                precisa_logar = False
            else:
                log(tag, "⚠️ Sessão expirada. Refazendo login...")
                tocar_alerta(
                    "SESSÃO EXPIRADA!",
                    f"A conta {conta['id_conta']} precisa refazer login.",
                    tipo="erro"
                )

        if precisa_logar:
            await executar_login(page, context, conta, tag)
            log(tag, "Navegando para a aba de jogos...")
            try:
                await page.click('button.menu-item.ingressos', timeout=3000)
                await asyncio.sleep(0.5)
                await page.click('a.submenu-item[href="/jogos/"]', timeout=3000)
            except Exception:
                await page.goto("https://www.fieltorcedor.com.br/jogos/", timeout=60000)

        await page.evaluate("document.body.style.zoom = '75%'")

        url_setores = None

        log(tag, f"⏳ Procurando pelo jogo com o filtro '{conta['termo_busca_jogo']}'...")
        while True:
            try:
                current_url = page.url

                # Detecta se deslogou no meio da espera na página de jogos
                if "login" in current_url.lower() or await page.locator('input[name="username"]').count() > 0:
                    log(tag, "🚨 SESSÃO DESLOGADA detectada! Iniciando relogin...")
                    tocar_alerta(
                        "SESSÃO DESLOGADA!",
                        f"Conta {conta['id_conta']} caiu para o login. Relogando...",
                        tipo="erro"
                    )
                    await executar_login(page, context, conta, tag)
                    await page.goto("https://www.fieltorcedor.com.br/jogos/", timeout=60000)
                    continue

                if "setores" in current_url:
                    url_setores = current_url
                    await page.evaluate("document.body.style.zoom = '70%'")
                    log(tag, f"🎯 Página de setores detectada: {url_setores}")
                    break

                jogos_cards = page.locator('div.item')
                count = await jogos_cards.count()
                await page.evaluate("document.body.style.zoom = '70%'")

                encontrou_e_clicou = False
                for i in range(count):
                    card = jogos_cards.nth(i)
                    texto_card = await card.inner_text()

                    if conta["termo_busca_jogo"] in normalizar_texto(texto_card):
                        log(tag, "🏟️ Jogo alvo encontrado na lista!")
                        botao_compre = card.locator('a.btn-primary:has-text("COMPRE AGORA")')
                        if await botao_compre.count() > 0 and await botao_compre.is_visible():
                            log(tag, "⚡ Clicando automaticamente em 'COMPRE AGORA'...")
                            await botao_compre.click()
                            encontrou_e_clicou = True
                            break

                card_minha_vida = page.locator('div.meuplano-card.mv:has-text("Minha Vida")')
                botao_comprar_plano = card_minha_vida.locator('p.btn.btn-link')
                if await botao_comprar_plano.count() > 0 and await botao_comprar_plano.is_visible():
                    log(tag, "⚡ Clicando automaticamente no 'Comprar' do plano...")
                    await botao_comprar_plano.click()
                    await asyncio.sleep(1)

                if encontrou_e_clicou:
                    await asyncio.sleep(2)
                    continue
            except Exception:
                pass

            await asyncio.sleep(2)
            try:
                await page.reload(timeout=5000)
            except Exception:
                pass

        log(tag, "🚀 Conta entrou no evento, iniciando o sniper...")
        while True:
            try:
                current_url = page.url

                # Detecta se deslogou no meio do sniper nos setores
                if "login" in current_url.lower() or await page.locator('input[name="username"]').count() > 0:
                    log(tag, "🚨 SESSÃO DESLOGADA no meio do sniper! Relogando...")
                    tocar_alerta(
                        "SESSÃO DESLOGADA!",
                        f"Conta {conta['id_conta']} caiu para o login durante o sniper!",
                        tipo="erro"
                    )
                    await executar_login(page, context, conta, tag)
                    await page.goto(url_setores, timeout=15000, wait_until="domcontentloaded")
                    await page.evaluate("document.body.style.zoom = '70%'")
                    continue

                if "setores" not in current_url:
                    log(tag, "↩️ Fora da tela de setores. Retornando para o mapa...")
                    await page.goto(url_setores, timeout=15000, wait_until="domcontentloaded")
                    await page.evaluate("document.body.style.zoom = '70%'")
                    await asyncio.sleep(1)
                    continue
                else:
                    url_setores = current_url

                setor_alvo = None
                id_setor_encontrado = None

                # 1. Busca na lista configurada (Norte, Sul ou todos da SUPREMA)
                for id_s in conta["setores_desejados"]:
                    locator_setor = page.locator(f'a:has(g#{id_s}:not(.disabled))').first
                    if await locator_setor.count() > 0:
                        setor_alvo = locator_setor
                        id_setor_encontrado = id_s.upper()
                        break

                # 2. Fallback para modo SUPREMA: captura qualquer outro setor do SVG que não esteja 'disabled'
                if not setor_alvo and conta.get("modo_suprema"):
                    locator_qualquer = page.locator('a:has(g.sector:not(.disabled))').first
                    if await locator_qualquer.count() > 0:
                        setor_alvo = locator_qualquer
                        id_attr = await locator_qualquer.locator('g.sector').first.get_attribute("id")
                        id_setor_encontrado = (id_attr or "DESCONHECIDO").upper()

                if setor_alvo:
                    log(tag, f"🚨🚨🚨 SETOR {id_setor_encontrado} LIBEROU! 🚨🚨🚨")
                    # Dispara alerta sonoro em background para não atrasar nenhum milissegundo do clique
                    asyncio.create_task(
                        asyncio.to_thread(
                            tocar_alerta,
                            f"SETOR {id_setor_encontrado} LIBEROU!",
                            f"Tentando reservar para {conta['nome_alvo']}...",
                            "setor_liberado",
                        )
                    )

                    try:
                        # 1. Clique direto sem travar esperando navegação (no_wait_after=True)
                        await setor_alvo.click(force=True, no_wait_after=True, timeout=2000)

                        # 2. Vigia abertura do modo OU aviso de esgotado (timeout reduzido para 3000ms)
                        log(tag, "🎟️ Iniciando reserva...")
                        label_modo = page.locator('label[for="id_mode_0"]')
                        aviso_esgotado = page.locator(
                            'text=/esgotad|indispon[íi]vel|n[ãa]o h[áa] ingressos|limite atingido/i'
                        ).first

                        await label_modo.or_(aviso_esgotado).first.wait_for(state="visible", timeout=3000)
                        if await aviso_esgotado.is_visible():
                            raise Exception("Setor esgotou antes de abrir o modo de compra")

                        await label_modo.click(force=True, no_wait_after=True, timeout=1500)
                        await page.locator('button:has-text("Prosseguir")').click(
                            force=True, no_wait_after=True, timeout=2000
                        )

                        # 3. Vigia checkbox do dependente OU redirecionamento de volta para /setores/
                        log(tag, f"👤 Marcando dependente/opção {conta['nome_alvo']}...")
                        checkbox_dep = page.locator(conta["id_checkbox"])

                        espera_dep = asyncio.create_task(
                            checkbox_dep.or_(aviso_esgotado).first.wait_for(state="visible", timeout=3000)
                        )
                        espera_redirect = asyncio.create_task(
                            page.wait_for_url("**/setores/**", timeout=3000)
                        )

                        done, pending = await asyncio.wait(
                            {espera_dep, espera_redirect},
                            return_when=asyncio.FIRST_COMPLETED,
                        )
                        for task in pending:
                            task.cancel()

                        if espera_redirect in done:
                            raise Exception("Site redirecionou de volta aos setores (ingresso esgotou)")

                        await espera_dep

                        if await aviso_esgotado.is_visible():
                            raise Exception("Ingresso esgotou antes da tela de dependentes")

                        await checkbox_dep.check(force=True, no_wait_after=True, timeout=1500)
                        await page.locator("#submit_fieltorcedor_booking_by_dependente_form").click(
                            force=True, no_wait_after=True, timeout=2000
                        )

                        # 4. Espera pelo <select> de atribuição (3500ms)
                        log(tag, "👤 Selecionando o nome na lista de atribuição...")
                        select_locator = page.locator('select[name="attendee_membership"]')
                        await select_locator.or_(aviso_esgotado).first.wait_for(state="visible", timeout=3500)

                        if await aviso_esgotado.is_visible():
                            raise Exception("Outro usuário pegou o último ingresso antes da atribuição")

                        opcoes_validas = select_locator.locator('option:not([disabled])')
                        qtd_opcoes = await opcoes_validas.count()

                        if qtd_opcoes > 0:
                            primeiro_valor = await opcoes_validas.nth(0).get_attribute("value")
                            text_opcao = await opcoes_validas.nth(0).inner_text()
                            log(tag, f"👤 Selecionando automaticamente: '{text_opcao.strip()}'")
                            await select_locator.select_option(value=primeiro_valor)
                        else:
                            raise Exception("Nenhuma opção válida disponível no select de atribuição.")

                        log(tag, "🎟️ Clicando em 'Atribuir Ingresso'...")
                        await page.locator(
                            'button[type="submit"][name="action"]:has-text("Atribuir Ingresso")'
                        ).click(force=True, no_wait_after=True, timeout=2500)

                        log(tag, "⏳ Aguardando botão 'Continuar' ficar habilitado...")
                        botao_continuar = page.locator('a#confirmation[aria-disabled="false"]')
                        await botao_continuar.or_(aviso_esgotado).first.wait_for(state="visible", timeout=5000)

                        if await aviso_esgotado.is_visible():
                            raise Exception("Ingresso expirou/esgotou antes da confirmação final")

                        log(tag, "⚡ Clicando em 'Continuar'...")
                        await botao_continuar.click(force=True, no_wait_after=True, timeout=2500)

                        fim_bot = datetime.now()
                        tempo_total = fim_bot - inicio_bot
                        log(tag, f"⏱️ Tempo total do processo: {str(tempo_total).split('.')[0]}")

                        tocar_alerta(
                            "INGRESSO RESERVADO!",
                            f"Reserva concluída para {conta['nome_alvo']}. Conclua o pagamento!",
                            tipo="sucesso",
                        )
                        break

                    except Exception as erro_reserva:
                        log(tag, f"⚠️ Falha no meio da reserva ({erro_reserva}). Voltando para a página de setores...")
                        try:
                            if "setores" not in page.url:
                                await page.goto(url_setores, timeout=8000, wait_until="domcontentloaded")
                            await page.evaluate("document.body.style.zoom = '70%'")
                        except Exception:
                            pass
                        continue

                await asyncio.sleep(1)
                await page.reload(timeout=10000)

            except Exception:
                await asyncio.sleep(1)
                try:
                    if url_setores and "setores" not in page.url:
                        await page.goto(url_setores, timeout=10000, wait_until="domcontentloaded")
                    else:
                        await page.reload(timeout=5000)
                except Exception:
                    pass
                continue

        await asyncio.sleep(1800)

    except Exception as erro_sessao:
        log(tag, f"⚠️ A sessão sofreu uma interrupção: {erro_sessao}")


async def main():
    print("========================================")
    print("      CONFIGURAÇÃO DO BOT - FIEL")
    print("========================================")
    print("Selecione a conta para esta execução:")

    for idx, conta in enumerate(CONTAS, 1):
        print(f"  {idx} - {conta['id_conta']} ({conta['nome_alvo']})")

    while True:
        escolha = input(f"\n👤 Digite o número da conta (1 a {len(CONTAS)}): ").strip()
        if escolha.isdigit() and 1 <= int(escolha) <= len(CONTAS):
            conta_escolhida = CONTAS[int(escolha) - 1].copy()
            break
        print(f"❌ Opção inválida. Digite um número de 1 a {len(CONTAS)}.")

    print("\n========================================")
    print("           SELEÇÃO DO JOGO")
    print("========================================")

    while True:
        rival = input("\n⚽ Digite o nome do rival: ").strip()
        if rival:
            break
        print("❌ Digite o nome de um rival válido.")

    novo_termo = normalizar_texto(rival)

    print("\n========================================")
    print("           SELEÇÃO DE SETORES")
    print("========================================")
    print("1 - Procurar somente NORTE")
    print("2 - Procurar somente SUL")
    print("3 - Procurar NORTE E SUL")
    print("4 - SUPREMA (Qualquer setor disponível)")
    print("========================================")

    modo_suprema = False
    while True:
        opcao_setor = input("\n🎯 Escolha o setor (1, 2, 3 ou 4): ").strip()
        if opcao_setor == "1":
            setores_escolhidos = ["norte"]
            break
        elif opcao_setor == "2":
            setores_escolhidos = ["sul"]
            break
        elif opcao_setor == "3":
            setores_escolhidos = ["norte", "sul"]
            break
        elif opcao_setor == "4":
            setores_escolhidos = SETORES_SUPREMA
            modo_suprema = True
            break
        else:
            print("❌ Opção inválida. Digite 1, 2, 3 ou 4.")

    conta_escolhida["termo_busca_jogo"] = novo_termo
    conta_escolhida["setores_desejados"] = setores_escolhidos
    conta_escolhida["modo_suprema"] = modo_suprema

    resumo_setores = (
        "SUPREMA (TODOS OS SETORES DISPONÍVEIS)"
        if modo_suprema
        else ", ".join(s.upper() for s in setores_escolhidos)
    )

    print(f"\n🚀 Iniciando o bot para {conta_escolhida['id_conta']} ({conta_escolhida['nome_alvo']})")
    print(f"🎯 Jogo alvo: Corinthians x {novo_termo}")
    print(f"🏟️ Setores: {resumo_setores}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            channel="chrome",
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ]
        )

        await rodar_bot(browser, conta_escolhida)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
