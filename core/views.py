from django.shortcuts import render, redirect
from django.contrib import messages

from modulos.vendas import (
    listar_veiculos_nunca_vendidos,
    listar_vendas,
    buscar_venda_por_id,
    registrar_venda,
    atualizar_venda,
    remover_venda,
    listar_itens_da_venda,
    adicionar_item_venda,
    remover_item_venda,
)
from modulos.pessoas import (
    listar_clientes,
    adicionar_cliente,
    atualizar_cliente,
    remover_cliente,
    listar_colaboradores,
    adicionar_colaborador,
    atualizar_colaborador,
    remover_colaborador,
    listar_cargos,
    adicionar_cargo,
    adicionar_telefone_pessoa,
    remover_telefone_pessoa,
    listar_pessoas_cliente_e_colaborador,
)
from modulos.estoque import (
    listar_veiculos,
    filtrar_veiculos,
    registrar_veiculo,
    atualizar_veiculo,
    remover_veiculo,
    listar_modelos,
    registrar_modelo,
    atualizar_modelo,
    remover_modelo,
    listar_marcas,
    registrar_marca,
    atualizar_marca,
    remover_marca,
    listar_montadoras,
    registrar_montadora,
    atualizar_montadora,
    remover_montadora,
    listar_categorias,
    registrar_categoria,
    atualizar_categoria,
    remover_categoria,
    listar_filiais,
    listar_opcionais,
    registrar_opcional,
    associar_opcional_veiculo,
)
from modulos.consultas import (
    consultar_historico_precos,
    consultar_preco_na_data,
    buscar_veiculos_por_jsonb,
    buscar_veiculos_por_tags,
    exportar_catalogo_xml,
    buscar_veiculos_texto_completo,
    listar_linha_do_tempo_veiculo,
    registrar_manutencao,
    registrar_test_drive,
    buscar_filiais_mais_proximas,
    verificar_cobertura_entrega,
    relatorio_estoque_por_marca_categoria,
    relatorio_desempenho_vendedores,
    relatorio_veiculos_acima_media_categoria,
)

STATUS_VEICULO_OPCOES = ['Disponível', 'Reservado', 'Vendido', 'Manutenção']


def view_home(request):
    """Página inicial com acesso a todas as rotas do sistema."""
    return render(request, "home.html")


def view_vendas(request):
    """View do Módulo de Vendas (CRUD normalizado, Itens e Relatório EXCEPT)."""
    mensagem = None
    erro = None
    venda_para_editar = None

    venda_selecionada_id = request.POST.get('id_venda') or request.GET.get('venda_id')

    if request.method == 'POST':
        acao = request.POST.get('acao')

        if acao == 'cadastrar':
            id_cliente = request.POST.get('id_cliente')
            id_colaborador = request.POST.get('id_colaborador')
            id_veiculo = request.POST.get('id_veiculo')

            if id_cliente and id_colaborador and id_veiculo:
                try:
                    if registrar_venda(int(id_cliente), int(id_colaborador), int(id_veiculo)):
                        mensagem = "Venda cadastrada com sucesso!"
                    else:
                        erro = "Erro ao registrar a venda. Confira se o cliente, colaborador e veículo disponível existem."
                except ValueError:
                    erro = "Insira valores numéricos válidos."
            else:
                erro = "Preencha todos os campos."

        elif acao == 'atualizar':
            id_venda = request.POST.get('id_venda')
            id_cliente = request.POST.get('id_cliente')
            id_colaborador = request.POST.get('id_colaborador')

            if id_venda and id_cliente and id_colaborador:
                if atualizar_venda(id_venda, id_cliente, id_colaborador):
                    mensagem = f"Venda ID #{id_venda} atualizada com sucesso!"
                else:
                    erro = "Erro ao atualizar a venda no banco de dados."
            else:
                erro = "Preencha todos os campos para atualizar."

        elif acao == 'excluir':
            id_venda = request.POST.get('id_venda')
            if id_venda:
                if remover_venda(id_venda):
                    mensagem = f"Venda ID #{id_venda} (e seus itens) cancelada com sucesso!"
                    venda_selecionada_id = None
                else:
                    erro = "Erro ao remover a venda do banco de dados."

        elif acao == 'adicionar_item':
            id_venda = request.POST.get('id_venda')
            id_veiculo = request.POST.get('id_veiculo')

            if id_venda and id_veiculo:
                try:
                    id_venda_num = int(id_venda)
                    id_veiculo_num = int(id_veiculo)

                    if adicionar_item_venda(id_venda_num, id_veiculo_num):
                        mensagem = f"Item (Veículo #{id_veiculo_num}) adicionado à Venda #{id_venda_num} e total atualizado por trigger!"
                    else:
                        erro = "Erro ao inserir item no banco. Confira se o veículo existe e está disponível."

                    venda_selecionada_id = id_venda
                except ValueError:
                    erro = "Insira um valor numérico válido para o ID do Veículo."
            else:
                erro = "Informe o ID do veículo."

        elif acao == 'remover_item':
            id_item_venda = request.POST.get('id_item_venda')
            id_venda = request.POST.get('id_venda')
            if id_item_venda and id_venda:
                if remover_item_venda(id_item_venda, id_venda):
                    mensagem = "Item removido da venda e valor total atualizado por trigger!"
                    venda_selecionada_id = id_venda
                else:
                    erro = "Erro ao remover o item da venda."

    editar_id = request.GET.get('editar_id')
    if editar_id:
        venda_para_editar = buscar_venda_por_id(editar_id)

    vendas = listar_vendas()

    itens_venda = []
    if venda_selecionada_id:
        itens_venda = listar_itens_da_venda(venda_selecionada_id)

    veiculos_sem_venda = listar_veiculos_nunca_vendidos()

    contexto = {
        'vendas': vendas,
        'clientes': listar_clientes(),
        'colaboradores': listar_colaboradores(),
        'venda_para_editar': venda_para_editar,
        'venda_selecionada_id': venda_selecionada_id,
        'itens_venda': itens_venda,
        'veiculos_sem_venda': veiculos_sem_venda,
        'mensagem': mensagem,
        'erro': erro,
    }
    return render(request, 'vendas.html', contexto)


def view_estoque(request):
    """View do módulo de estoque normalizado (Veículos, Modelos, Marcas,
    Montadoras, Categorias, Filiais e Opcionais).
    """
    if request.method == "POST":
        acao = request.POST.get("acao")

        try:
            sucesso = False

            if acao == "inserir_veiculo":
                sucesso = registrar_veiculo(
                    int(request.POST["id_modelo"]),
                    int(request.POST["id_filial"]),
                    int(request.POST["ano_fabricacao"]),
                    request.POST["cor"],
                    request.POST["motorizacao"],
                    int(request.POST["quilometragem"]),
                    float(request.POST["preco"]),
                    request.POST.get("status", "Disponível"),
                    request.POST.get("especificacoes_extras") or "{}",
                    request.POST.get("tags", ""),
                    request.POST.get("descricao_anuncio", ""),
                )

            elif acao == "atualizar_veiculo":
                sucesso = atualizar_veiculo(
                    int(request.POST["id_veiculo"]),
                    id_modelo=int(request.POST["id_modelo"]),
                    id_filial=int(request.POST["id_filial"]),
                    ano_fabricacao=int(request.POST["ano_fabricacao"]),
                    cor=request.POST["cor"].strip(),
                    motorizacao=request.POST["motorizacao"].strip(),
                    quilometragem=int(request.POST["quilometragem"]),
                    preco=float(request.POST["preco"]),
                    status=request.POST["status"],
                )

            elif acao == "remover_veiculo":
                sucesso = remover_veiculo(int(request.POST["id_veiculo"]))

            elif acao == "inserir_modelo":
                sucesso = registrar_modelo(
                    request.POST["nome_modelo"].strip(),
                    int(request.POST["id_marca"]),
                    int(request.POST["id_categoria"]),
                )

            elif acao == "atualizar_modelo":
                sucesso = atualizar_modelo(
                    int(request.POST["id_modelo"]),
                    request.POST["nome_modelo"].strip(),
                    int(request.POST["id_marca"]),
                    int(request.POST["id_categoria"]),
                )

            elif acao == "remover_modelo":
                sucesso = remover_modelo(int(request.POST["id_modelo"]))

            elif acao == "inserir_marca":
                sucesso = registrar_marca(
                    request.POST["nome_marca"].strip(),
                    int(request.POST["id_montadora"]),
                )

            elif acao == "atualizar_marca":
                sucesso = atualizar_marca(
                    int(request.POST["id_marca"]),
                    request.POST["nome_marca"].strip(),
                    int(request.POST["id_montadora"]),
                )

            elif acao == "remover_marca":
                sucesso = remover_marca(int(request.POST["id_marca"]))

            elif acao == "inserir_montadora":
                sucesso = registrar_montadora(
                    request.POST["nome_montadora"].strip(),
                    request.POST.get("pais_origem", "Não informado").strip(),
                )

            elif acao == "atualizar_montadora":
                sucesso = atualizar_montadora(
                    int(request.POST["id_montadora"]),
                    request.POST["nome_montadora"].strip(),
                    request.POST.get("pais_origem", "Não informado").strip(),
                )

            elif acao == "remover_montadora":
                sucesso = remover_montadora(int(request.POST["id_montadora"]))

            elif acao == "inserir_categoria":
                sucesso = registrar_categoria(request.POST["nome_categoria"].strip())

            elif acao == "atualizar_categoria":
                sucesso = atualizar_categoria(
                    int(request.POST["id_categoria"]),
                    request.POST["nome_categoria"].strip(),
                )

            elif acao == "remover_categoria":
                sucesso = remover_categoria(int(request.POST["id_categoria"]))

            elif acao == "inserir_opcional":
                sucesso = registrar_opcional(request.POST["nome_opcional"].strip())

            elif acao == "associar_opcional":
                sucesso = associar_opcional_veiculo(
                    int(request.POST["id_veiculo"]),
                    int(request.POST["id_opcional"]),
                )

            if sucesso:
                messages.success(request, "Operação realizada com sucesso!")
            else:
                messages.error(
                    request,
                    "Não foi possível realizar a operação. Verifique os dados ou os registros relacionados."
                )

        except (ValueError, KeyError):
            messages.error(request, "Dados inválidos. Confira os campos preenchidos.")

        return redirect("estoque")

    contexto = {
        "veiculos": listar_veiculos(),
        "modelos": listar_modelos(),
        "marcas": listar_marcas(),
        "montadoras": listar_montadoras(),
        "categorias": listar_categorias(),
        "filiais": listar_filiais(),
        "opcionais": listar_opcionais(),
        "status_opcoes": STATUS_VEICULO_OPCOES,
    }
    return render(request, "estoque.html", contexto)


def view_pessoas(request):
    """View do módulo de pessoas (Generalização pessoa -> cliente / colaborador,
    cargos normalizados e telefones multivalorados).
    """
    if request.method == "POST":
        acao = request.POST.get("acao")
        sucesso = False

        try:
            if acao == "inserir_cliente":
                sucesso = adicionar_cliente(
                    request.POST["nome"].strip(),
                    request.POST["email"].strip(),
                    request.POST["cpf"].strip(),
                    request.POST.get("telefone", "").strip(),
                    request.POST.get("tipo_telefone", "Celular").strip(),
                )

            elif acao == "atualizar_cliente":
                sucesso = atualizar_cliente(
                    request.POST["cpf"].strip(),
                    nome=request.POST["nome"].strip(),
                    email=request.POST["email"].strip(),
                    telefone=request.POST.get("telefone", "").strip() or None,
                )

            elif acao == "remover_cliente":
                sucesso = remover_cliente(request.POST["cpf"].strip())

            elif acao == "inserir_colaborador":
                sucesso = adicionar_colaborador(
                    request.POST["nome"].strip(),
                    request.POST["cpf"].strip(),
                    int(request.POST["id_cargo"]),
                )

            elif acao == "atualizar_colaborador":
                sucesso = atualizar_colaborador(
                    request.POST["cpf"].strip(),
                    nome=request.POST["nome"].strip(),
                    id_cargo=int(request.POST["id_cargo"]),
                )

            elif acao == "remover_colaborador":
                sucesso = remover_colaborador(request.POST["cpf"].strip())

            elif acao == "inserir_cargo":
                sucesso = adicionar_cargo(
                    request.POST["nome_cargo"].strip(),
                    float(request.POST["comissao_percentual"]),
                )

            elif acao == "adicionar_telefone":
                sucesso = adicionar_telefone_pessoa(
                    request.POST["cpf"].strip(),
                    request.POST["telefone"].strip(),
                    request.POST.get("tipo", "Celular").strip(),
                )

            elif acao == "remover_telefone":
                sucesso = remover_telefone_pessoa(
                    request.POST["cpf"].strip(),
                    request.POST["telefone"].strip(),
                )

            if sucesso:
                messages.success(request, "Operação realizada com sucesso!")
            else:
                messages.error(
                    request,
                    "Não foi possível realizar a operação. Verifique os dados ou registros relacionados."
                )

        except (ValueError, KeyError):
            messages.error(request, "Dados inválidos. Confira os campos.")

        return redirect("pessoas")

    contexto = {
        "clientes": listar_clientes(),
        "colaboradores": listar_colaboradores(),
        "cargos": listar_cargos(),
        "pessoas_duplo_papel": listar_pessoas_cliente_e_colaborador(),
    }
    return render(request, "pessoas.html", contexto)


def view_consultas(request):
    """View interativa das consultas do Minimundo e dos Capítulos 6, 7 e 8."""
    if request.method == "POST":
        acao = request.POST.get("acao")
        sucesso = False
        try:
            if acao == "registrar_manutencao":
                sucesso = registrar_manutencao(
                    int(request.POST["id_veiculo"]),
                    request.POST["descricao"],
                    request.POST["oficina"],
                    request.POST["tipo_servico"],
                    float(request.POST["custo"]),
                )
            elif acao == "registrar_test_drive":
                sucesso = registrar_test_drive(
                    int(request.POST["id_veiculo"]),
                    request.POST["descricao"],
                    int(request.POST["id_cliente"]),
                    int(request.POST["id_colaborador"]),
                    int(request.POST["duracao_minutos"]),
                    request.POST.get("avaliacao") or None,
                )
            if sucesso:
                messages.success(request, "Evento registrado com sucesso (Herança INHERITS)!")
            else:
                messages.error(request, "Não foi possível registrar o evento.")
        except (ValueError, KeyError):
            messages.error(request, "Dados inválidos no formulário de evento.")
        return redirect("consultas")

    # 1. Filtro Minimundo
    filtro_minimundo = filtrar_veiculos(
        marca=request.GET.get("marca") or None,
        modelo=request.GET.get("modelo") or None,
        categoria=request.GET.get("categoria") or None,
        cor=request.GET.get("cor") or None,
        motorizacao=request.GET.get("motorizacao") or None,
        ano_min=request.GET.get("ano_min") or None,
        km_max=request.GET.get("km_max") or None,
        preco_max=request.GET.get("preco_max") or None,
        status=request.GET.get("status") or None,
    )

    # 2. Full-Text Search (Cap. 8)
    termo_fts = request.GET.get("termo_fts", "").strip()
    resultado_fts = buscar_veiculos_texto_completo(termo_fts) if termo_fts else []

    # 3. JSONB e Arrays (Cap. 8)
    resultado_jsonb = buscar_veiculos_por_jsonb(
        combustivel=request.GET.get("combustivel") or None,
        potencia_min=request.GET.get("potencia_min") or None,
        tracao=request.GET.get("tracao") or None,
    )
    tags_busca = request.GET.get("tags_busca", "").strip()
    resultado_tags = buscar_veiculos_por_tags(tags_busca) if tags_busca else []

    # 4. Espacial: Nearest-Neighbor e Cobertura (Cap. 8)
    lat = request.GET.get("lat", "-10.2000")
    lon = request.GET.get("lon", "-48.3300")
    try:
        filiais_proximas = buscar_filiais_mais_proximas(float(lat), float(lon))
        cobertura = verificar_cobertura_entrega(float(lat), float(lon))
    except ValueError:
        filiais_proximas, cobertura = [], []

    # 5. Temporal: Histórico e Snapshot (Cap. 7)
    snap_veiculo = request.GET.get("snap_veiculo", "2")
    snap_data = request.GET.get("snap_data", "2026-07-15")
    snapshot_preco = None
    if snap_veiculo and snap_data:
        try:
            snapshot_preco = consultar_preco_na_data(int(snap_veiculo), snap_data)
        except ValueError:
            snapshot_preco = None

    # 6. XML (Cap. 8)
    mostrar_xml = request.GET.get("ver_xml") == "1"
    catalogo_xml = exportar_catalogo_xml(apenas_disponiveis=True) if mostrar_xml else ""

    contexto = {
        "veiculos": listar_veiculos(),
        "clientes": listar_clientes(),
        "colaboradores": listar_colaboradores(),
        "status_opcoes": STATUS_VEICULO_OPCOES,
        "filtro_minimundo": filtro_minimundo,
        "termo_fts": termo_fts,
        "resultado_fts": resultado_fts,
        "resultado_jsonb": resultado_jsonb,
        "tags_busca": tags_busca,
        "resultado_tags": resultado_tags,
        "lat": lat,
        "lon": lon,
        "filiais_proximas": filiais_proximas,
        "cobertura": cobertura,
        "historico_precos": consultar_historico_precos(),
        "snap_veiculo": snap_veiculo,
        "snap_data": snap_data,
        "snapshot_preco": snapshot_preco,
        "linha_do_tempo": listar_linha_do_tempo_veiculo(),
        "relatorio_estoque": relatorio_estoque_por_marca_categoria(),
        "relatorio_vendedores": relatorio_desempenho_vendedores(),
        "acima_media": relatorio_veiculos_acima_media_categoria(),
        "catalogo_xml": catalogo_xml,
        "get_params": request.GET,
    }
    return render(request, "consultas.html", contexto)
