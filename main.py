import sys
from modulos.estoque import listar_veiculos, filtrar_veiculos
from modulos.pessoas import (
    listar_clientes,
    listar_colaboradores,
    listar_pessoas_cliente_e_colaborador,
)
from modulos.vendas import listar_vendas, listar_veiculos_nunca_vendidos
from modulos.consultas import (
    consultar_historico_precos,
    consultar_preco_na_data,
    buscar_veiculos_por_jsonb,
    buscar_veiculos_por_tags,
    buscar_veiculos_texto_completo,
    listar_linha_do_tempo_veiculo,
    buscar_filiais_mais_proximas,
    verificar_cobertura_entrega,
    exportar_catalogo_xml,
    relatorio_estoque_por_marca_categoria,
    relatorio_desempenho_vendedores,
    relatorio_veiculos_acima_media_categoria,
)


def menu_principal():
    while True:
        print("\n" + "=" * 60)
        print("SISTEMA AURA MOTORS - MODO TERMINAL (ESQUEMA NORMALIZADO)")
        print("=" * 60)
        print("1.  Listar Catálogo Completo de Veículos (JOIN sem perdas)")
        print("2.  Filtrar Veículos por Características (Minimundo)")
        print("3.  Listar Clientes e Telefones (Cap. 6 + 1NF/4NF)")
        print("4.  Listar Colaboradores e Cargos (3NF/BCNF)")
        print("5.  Pessoas que são Cliente E Colaborador (INTERSECT - Cap. 6)")
        print("6.  Histórico de Vendas")
        print("7.  Veículos Nunca Vendidos (EXCEPT)")
        print("8.  Histórico Temporal e Snapshot de Preço (Cap. 7)")
        print("9.  Busca em JSONB / Tags Array (Cap. 8)")
        print("10. Busca Textual com Ranking TF-IDF/ts_rank (Cap. 8)")
        print("11. Linha do Tempo Polimórfica INHERITS (Cap. 8)")
        print("12. Filiais Mais Próximas e Cobertura Espacial (Cap. 8)")
        print("13. Exportar Catálogo Disponível em XML (Cap. 8)")
        print("14. Relatórios Gerenciais (GROUP BY, RANK, Subconsulta)")
        print("0.  Sair")
        print("=" * 60)

        opcao = input("Escolha uma opção: ").strip()

        if opcao == '1':
            print("\n--- CATÁLOGO DE VEÍCULOS (BCNF + 4NF) ---")
            for v in listar_veiculos():
                print(
                    f"#{v['id_veiculo']} | {v['marca']} {v['modelo']} ({v['categoria']}) "
                    f"| {v['ano_fabricacao']} | {v['cor']} | {v['motorizacao']} | "
                    f"{v['quilometragem']} km | R$ {v['preco']:.2f} | {v['status']} | "
                    f"Filial: {v['filial']}"
                )

        elif opcao == '2':
            marca = input("Marca (Enter para ignorar): ").strip() or None
            categoria = input("Categoria/Tipo (Enter para ignorar): ").strip() or None
            cor = input("Cor (Enter para ignorar): ").strip() or None
            preco_max = input("Preço máximo (Enter para ignorar): ").strip() or None
            resultados = filtrar_veiculos(marca=marca, categoria=categoria, cor=cor, preco_max=preco_max)
            print(f"\n--- RESULTADOS ({len(resultados)}) ---")
            for v in resultados:
                print(
                    f"#{v['id_veiculo']} | {v['marca']} {v['modelo']} | {v['cor']} | "
                    f"{v['motorizacao']} | {v['quilometragem']} km | R$ {v['preco']:.2f}"
                )

        elif opcao == '3':
            print("\n--- CLIENTES CADASTRADOS ---")
            for c in listar_clientes():
                print(
                    f"ID: {c['id_cliente']} | Nome: {c['nome']} | CPF: {c['cpf']} | "
                    f"E-mail: {c['email']} | Telefones: {c['telefones']}"
                )

        elif opcao == '4':
            print("\n--- COLABORADORES ---")
            for colab in listar_colaboradores():
                print(
                    f"ID: {colab['id_colaborador']} | Nome: {colab['nome']} | "
                    f"CPF: {colab['cpf']} | Cargo: {colab['cargo']} "
                    f"(Comissão: {colab['comissao_percentual']}%)"
                )

        elif opcao == '5':
            print("\n--- ESPECIALIZAÇÃO SOBREPOSTA (INTERSECT) ---")
            for p in listar_pessoas_cliente_e_colaborador():
                print(f"ID: {p['id_pessoa']} | Nome: {p['nome']} | CPF: {p['cpf']}")

        elif opcao == '6':
            print("\n--- HISTÓRICO DE VENDAS ---")
            for v in listar_vendas():
                print(
                    f"Venda #{v['id_venda']} | Data: {v['data_venda']} | "
                    f"Total: R$ {v['valor_total']:.2f} | Itens: {v['qtd_itens']} | "
                    f"Cliente: {v['nome_cliente']} | Vendedor: {v['nome_colaborador']}"
                )

        elif opcao == '7':
            print("\n--- VEÍCULOS NUNCA VENDIDOS (EXCEPT) ---")
            for v in listar_veiculos_nunca_vendidos():
                print(
                    f"ID: {v['id_veiculo']} | {v['marca']} {v['modelo']} "
                    f"({v['ano_fabricacao']}, {v['cor']}) | R$ {v['preco']:.2f} | {v['status']}"
                )

        elif opcao == '8':
            print("\n--- HISTÓRICO TEMPORAL DE PREÇOS ---")
            for h in consultar_historico_precos():
                print(
                    f"Veículo #{h['id_veiculo']} ({h['marca']} {h['modelo']}) | "
                    f"R$ {h['preco']:.2f} | De: {h['valido_de']} | Até: {h['valido_ate']} [{h['situacao']}]"
                )
            snap = consultar_preco_na_data(2, '2026-07-15')
            if snap:
                print(f"\nSnapshot Veículo #2 em 2026-07-15: R$ {snap['preco']:.2f}")

        elif opcao == '9':
            print("\n--- JSONB: Veículos com >= 200 cv ---")
            for v in buscar_veiculos_por_jsonb(potencia_min=200):
                print(
                    f"#{v['id_veiculo']} | {v['marca']} {v['modelo']} | "
                    f"{v['potencia_cv']} cv | {v['combustivel']} | {v['cambio']}"
                )
            print("\n--- ARRAYS (@>): Veículos com tag 'garantia_fabrica' ---")
            for v in buscar_veiculos_por_tags(['garantia_fabrica']):
                print(f"#{v['id_veiculo']} | {v['marca']} {v['modelo']} | Tags: {v['tags_texto']}")

        elif opcao == '10':
            termo = input("Termo de busca (ex: turbo couro, hibrido economico): ").strip() or "turbo couro"
            print(f"\n--- BUSCA TEXTUAL: '{termo}' ---")
            for v in buscar_veiculos_texto_completo(termo):
                print(
                    f"#{v['id_veiculo']} | {v['marca']} {v['modelo']} | "
                    f"Relevância: {v['relevancia']} | {v['trecho_destaque']}"
                )

        elif opcao == '11':
            print("\n--- LINHA DO TEMPO POLIMÓRFICA (INHERITS) ---")
            for ev in listar_linha_do_tempo_veiculo():
                print(
                    f"[{ev['tipo_evento']}] Veículo #{ev['id_veiculo']} ({ev['marca']} {ev['modelo']}) | "
                    f"{ev['data_evento']} | {ev['descricao']}"
                )

        elif opcao == '12':
            print("\n--- FILIAIS MAIS PRÓXIMAS DE PALMAS (-10.20, -48.33) ---")
            for f in buscar_filiais_mais_proximas(-10.20, -48.33):
                print(
                    f"{f['nome_filial']} | {f['distancia_km']} km | "
                    f"Disponíveis: {f['veiculos_disponiveis']} | {f['endereco_formatado']}"
                )
            print("\n--- COBERTURA DE ENTREGA (<@ CIRCLE) ---")
            for c in verificar_cobertura_entrega(-10.20, -48.33):
                print(f"Coberto por: {c['nome_filial']} (raio ~{c['raio_cobertura_km']} km)")

        elif opcao == '13':
            print("\n--- EXPORTAÇÃO XML DO CATÁLOGO ---")
            print(exportar_catalogo_xml(apenas_disponiveis=True))

        elif opcao == '14':
            print("\n--- ESTOQUE POR MARCA E CATEGORIA ---")
            for r in relatorio_estoque_por_marca_categoria():
                print(
                    f"{r['marca']} / {r['categoria']}: {r['total_veiculos']} veículos "
                    f"({r['disponiveis']} disp.) | Média: R$ {r['preco_medio']:.2f}"
                )
            print("\n--- DESEMPENHO DOS VENDEDORES (RANK + COMISSÃO) ---")
            for r in relatorio_desempenho_vendedores():
                print(
                    f"#{r['posicao']} {r['nome_colaborador']} ({r['cargo']} - {r['comissao_percentual']}%) | "
                    f"Vendas: {r['total_vendas']} | Total: R$ {r['faturamento_total']:.2f} | "
                    f"Comissão: R$ {r['comissao_acumulada']:.2f}"
                )
            print("\n--- VEÍCULOS ACIMA DA MÉDIA DA CATEGORIA (SUBCONSULTA) ---")
            for r in relatorio_veiculos_acima_media_categoria():
                print(
                    f"#{r['id_veiculo']} {r['marca']} {r['modelo']} ({r['categoria']}) | "
                    f"R$ {r['preco']:.2f} vs Média R$ {r['media_categoria']:.2f}"
                )

        elif opcao == '0':
            print("\nEncerrando o sistema Aura Motors. Até logo!")
            sys.exit()

        else:
            print("\n[!] Opção inválida. Tente novamente.")


if __name__ == "__main__":
    try:
        menu_principal()
    except KeyboardInterrupt:
        print("\n\nSistema encerrado pelo usuário.")
        sys.exit()
