# Guia da Interface — Aura Motors e o Banco de Dados

Este documento explica, tela por tela e botão por botão, o que cada parte da interface do sistema **Aura Motors** faz no banco de dados PostgreSQL — sem precisar ler código ou comandos SQL.

A ideia é servir como um guia rápido para entender (e explicar para outras pessoas) onde estão os cadastros simples, onde a normalização foi aplicada e quais recursos avançados de banco de dados funcionam nos bastidores de cada botão.

---

## Mapa Rápido para Apresentação

Se você quiser mostrar rapidamente um conceito específico de banco de dados usando a interface, vá direto para:

| Conceito de Banco de Dados | Onde mostrar na interface |
| --- | --- |
| **Cadastro simples (CRUD básico)** | **Estoque** → Montadoras, Categorias ou Opcionais; **Pessoas** → Cadastrar Cargo |
| **Normalização 3NF / BCNF (hierarquia sem repetição)** | **Estoque** → Montadora → Marca → Modelo → Veículo; **Pessoas** → Cargo separado do Colaborador |
| **Normalização 1NF / 4NF (atributos multivalorados e N:N)** | **Pessoas** → Adicionar/Remover Telefone; **Estoque** → Associar Opcional ao Veículo |
| **Generalização e Especialização Sobreposta** | **Pessoas** → Cadastrar um Colaborador com o mesmo CPF de um Cliente → seção **Especialização Sobreposta** (`INTERSECT`) |
| **Transação atômica e Integridade Referencial** | **Vendas** → Registrar Venda / Excluir Venda; **Estoque** ou **Pessoas** → tentar remover um item já vinculado a uma venda |
| **Trigger (gatilho automático) e Desnormalização Controlada** | **Vendas** → Adicionar/Remover Item (atualiza o Valor Total sozinho); **Estoque** → Atualizar preço de um veículo (gera histórico temporal sozinho) |
| **Operações de Conjuntos (`EXCEPT` e `INTERSECT`)** | **Vendas** → Veículos Nunca Vendidos (`EXCEPT`); **Pessoas** → Especialização Sobreposta (`INTERSECT`) |
| **View (Junção Sem Perdas)** | **Consultas** → Seção 1 (Filtro Combinado) e Seção 7 (Desempenho de Vendedores) |
| **Dados Semi-Estruturados (JSONB, Array, XML)** | **Estoque** → campos JSON e Tags ao cadastrar veículo; **Consultas** → Seção 3 |
| **Busca Textual com Ranking (Full-Text Search)** | **Consultas** → Seção 2 |
| **Dados Espaciais (`POINT`, `CIRCLE`) e Tipo Composto (UDT)** | **Consultas** → Seção 4 (Proximidade e Cobertura de Entrega) |
| **Dados Temporais (Histórico e Snapshot)** | **Consultas** → Seção 5 (Consultar Preço na Data) |
| **Herança Nativa de Tabelas (`INHERITS`)** | **Consultas** → Seção 6 (Manutenção + Test-Drive na mesma linha do tempo) |
| **Relatórios Analíticos (`GROUP BY`, `RANK`, Subconsulta)** | **Consultas** → Seção 7 (Relatórios Gerenciais) |

---

## 1. Tela `Home` (`/`)

A página inicial funciona apenas como um **painel de navegação** para os módulos do sistema.

- **Barra superior (`Início`, `Estoque`, `Vendas`, `Pessoas`, `Consultas`):** links diretos entre as telas.
- **Botões principais (`Acessar Estoque`, `Consultas Avançadas`) e Cartões de Rotas (`Estoque`, `Vendas`, `Pessoas`, `Consultas Avançadas`):** redirecionam para cada módulo.

**O que faz no banco de dados:**
- **Nenhuma operação.** Esta tela não lê, não grava e não altera dados no PostgreSQL — serve apenas para organizar o acesso às demais telas.

---

## 2. Tela `Estoque` (`/estoque/`)

Esta tela controla todo o catálogo de carros da concessionária. É aqui que aparece com mais clareza a **normalização em 3NF / BCNF e 4NF**: em vez de guardar tudo numa tabela gigante repetindo texto (como "Grupo Volkswagen", "Volkswagen", "Sedan" em cada carro), o banco divide o catálogo em uma cadeia limpa:

> **Montadora → Marca → Modelo (+ Categoria) → Veículo (+ Filial e Opcionais)**

No topo da tela, os **4 cartões de resumo** (`Veículos`, `Modelos`, `Marcas`, `Montadoras`) exibem apenas a contagem atual dos registros carregados de cada tabela.

### 2.1 Seção: Veículos em Estoque

- **Botão `Cadastrar Veículo`:**
  - Insere um novo carro na tabela principal de veículos, ligando-o por referência (chave estrangeira) a um **Modelo** e a uma **Filial** já cadastrados.
  - **Validações e tipos especiais usados no banco:**
    - **Status (`ENUM`):** aceita apenas valores controlados pelo próprio banco (`Disponível`, `Reservado`, `Vendido`, `Manutenção`).
    - **Especificações Extras (`JSONB`):** guarda uma ficha técnica flexível (potência, câmbio, combustível, capacidade de carga etc.) sem precisar criar dezenas de colunas vazias.
    - **Tags (`Array`):** guarda etiquetas de destaque (ex.: `unico_dono, garantia_fabrica`) em uma lista nativa do PostgreSQL.
    - **Descrição do Anúncio (`Full-Text Search`):** o texto salvo gera automaticamente uma coluna indexada de busca em português, usada depois na tela de Consultas.
  - **Ação automática (Trigger):** assim que o carro é criado, um gatilho do próprio banco registra automaticamente o preço inicial na tabela de **histórico temporal de preços**.

- **Tabela de Veículos em Estoque:**
  - Reconstrói a ficha completa de cada carro fazendo uma **junção sem perdas** entre 7 tabelas (`veículo`, `modelo`, `marca`, `montadora`, `categoria`, `filial` e `opcionais`), além de extrair cidade/estado do endereço composto da filial.

- **Botão `Atualizar` (em cada linha da tabela):**
  - Atualiza os dados editáveis daquele veículo diretamente no banco (modelo, filial, ano, cor, motorização, quilometragem, preço e status).
  - **Ação automática (Trigger temporal):** se você alterar o **Preço** e clicar em `Atualizar`, o banco percebe a mudança sozinho, encerra a data de validade do preço anterior e abre um novo registro vigente no histórico de preços — pronto para ser consultado na tela de Consultas.

- **Botão `Remover` (em cada linha da tabela):**
  - Remove o veículo do banco respeitando a **integridade referencial**:
    - Se o veículo **já estiver ligado a uma venda**, o banco bloqueia a exclusão para proteger o histórico financeiro.
    - Se puder ser removido, o banco apaga em cascata os vínculos dele com opcionais, histórico de preços e eventos.

### 2.2 Seção: Modelos de Veículo

Esta seção demonstra a **normalização 3NF / BCNF**: informações que pertencem ao modelo (qual é a marca e qual é a categoria, como "Jetta GLI" ser Volkswagen e Sedan) ficam aqui, e não repetidas em cada carro físico do pátio.

- **Botão `Adicionar Modelo`:** cadastro simples na tabela de modelos, vinculando o nome do modelo a uma **Marca** e a uma **Categoria** existentes (o banco impede duplicar o mesmo nome de modelo dentro da mesma marca).
- **Botão `Atualizar` (por linha):** altera o nome, a marca ou a categoria do modelo — e a mudança passa a valer automaticamente para todos os veículos ligados a ele, evitando inconsistências.
- **Botão `Remover` (por linha):** apaga o modelo, mas o banco bloqueia a remoção se ainda existir algum veículo usando esse modelo.

### 2.3 Seção: Marcas

Outro exemplo direto de **3NF / BCNF** (eliminação de dependência transitiva): uma marca (como *Audi* ou *Volkswagen*) pertence a uma montadora (*Grupo Volkswagen*). Separar isso impede que a montadora precise ser repetida em cada modelo ou carro.

- **Botão `Adicionar Marca`:** inserção simples na tabela de marcas, exigindo um nome único e o vínculo com uma **Montadora**.
- **Botão `Atualizar` (por linha):** atualiza o nome da marca ou troca a montadora controladora.
- **Botão `Remover` (por linha):** exclui a marca, desde que nenhum modelo esteja vinculado a ela.

### 2.4 Seção: Montadoras

É a base da hierarquia do catálogo.

- **Botão `Adicionar Montadora`:** cadastro simples que adiciona apenas dois dados diretos no banco: nome único da montadora e país de origem.
- **Botão `Atualizar` (por linha):** altera o nome e/ou o país de origem da montadora.
- **Botão `Remover` (por linha):** exclui a montadora, com bloqueio automático caso existam marcas associadas a ela.

### 2.5 Seção: Categorias e Opcionais

- **Botão `Adicionar Categoria`:** cadastro simples de um único campo (nome único, como *SUV*, *Hatch*, *Sedan*) na tabela de categorias. Os itens já salvos aparecem logo abaixo como etiquetas.
- **Botão `Adicionar Opcional`:** cadastro simples de um único campo (nome único, como *Teto Solar*, *Bancos em Couro*) no catálogo geral de opcionais.
- **Botão `Associar` (`Associar Opcional ao Veículo`):**
  - Aplica a **4ª Forma Normal (4NF)** por meio de um relacionamento **muitos-para-muitos (N:N)**.
  - Como um carro pode ter vários opcionais e um mesmo opcional aparece em vários carros, clicar em `Associar` apenas grava o par *(Veículo + Opcional)* em uma tabela intermediária própria (`veiculo_opcional`), sem criar listas de texto soltas e ignorando automaticamente associações repetidas.

---

## 3. Tela `Vendas` (`/vendas/`)

Esta tela gerencia as vendas da concessionária e mostra na prática **transações atômicas**, **triggers (gatilhos automáticos)**, **desnormalização controlada** e **operações de conjuntos**.

Os **4 cartões no topo** (`Vendas`, `Sem Venda`, `Clientes`, `Colaboradores`) mostram os totais atuais carregados do banco.

### 3.1 Seção: Nova Venda / Editar Venda

- **Botão `Registrar Venda`:**
  - Executa uma **transação completa** (se qualquer passo falhar, o banco desfaz tudo automaticamente para não deixar venda pela metade):
    1. Confere se o veículo existe e ainda não foi vendido (o banco também tem uma regra de unicidade que impede fisicamente que o mesmo carro seja vendido duas vezes).
    2. Cria o registro da venda ligando **Cliente**, **Colaborador (vendedor)** e a data de hoje.
    3. Cria o primeiro item da venda gravando o preço praticado naquele momento.
    4. **Trigger automático:** ao inserir o item, o banco calcula e atualiza sozinho o campo `Valor Total` da venda.
    5. Atualiza automaticamente o status do veículo no estoque para **`Vendido`**.

- **Botão `Salvar Alterações` (quando entra em modo `Editar Venda`):**
  - Atualiza na tabela de vendas apenas o **Cliente** e o **Colaborador** responsáveis.
  - Repare que o **Valor Total** não tem campo editável: ele é um **atributo derivado** (calculado a partir da soma dos itens) mantido por **desnormalização controlada via trigger** — assim ninguém consegue alterar o total manualmente e gerar divergência.

- **Botão `Cancelar Edição`:** apenas fecha o formulário de edição na interface, sem mexer no banco.

### 3.2 Seção: Histórico de Vendas

- **Tabela de Histórico:** cruza a tabela de vendas com `cliente` → `pessoa`, `colaborador` → `pessoa` → `cargo` e conta quantos itens pertencem a cada venda.
- **Botão `Ver Itens`:** consulta os veículos ligados àquela venda (puxando marca, modelo, ano, cor e preço praticado) e abre a seção **Itens da Venda** logo abaixo.
- **Botão `Editar`:** busca os dados daquela venda específica no banco para preencher o formulário de edição no topo.
- **Botão `Excluir`:**
  - Executa uma **transação de cancelamento**: primeiro devolve todos os veículos daquela venda para o status **`Disponível`** no estoque e depois apaga a venda.
  - Os registros de itens ligados a ela são removidos automaticamente pelo banco por **exclusão em cascata**.

### 3.3 Seção: Itens da Venda (aparece ao clicar em `Ver Itens`)

Permite que uma mesma venda tenha mais de um veículo.

- **Botão `Adicionar Item`:**
  - Adiciona outro veículo disponível à venda selecionada: grava o item na tabela de itens da venda, muda o status desse carro para **`Vendido`** e dispara o **trigger** que soma automaticamente o novo preço ao `Valor Total` da venda.
- **Botão `Remover Item`:**
  - Remove apenas aquele veículo da venda, devolve o status dele para **`Disponível`** e dispara o **trigger** para recalcular (reduzir) o `Valor Total` da venda.
- **Botão `Fechar Detalhes`:** apenas oculta a seção na tela, sem alterar o banco.

### 3.4 Seção: Veículos Nunca Vendidos

- **Tabela automática:** usa uma **operação de conjuntos de diferença (`EXCEPT`)**. O banco pega o conjunto de *todos os veículos do estoque* e subtrai o conjunto dos *veículos que já apareceram em algum item de venda*.
- Esse mesmo resultado abastece a lista de carros disponíveis nos seletores de `Nova Venda` e `Adicionar Item`.

---

## 4. Tela `Pessoas` (`/pessoas/`)

Esta tela demonstra três grandes conceitos de modelagem de banco de dados:
1. **Generalização e Especialização Sobreposta:** existe uma tabela base **`pessoa`** (com nome, CPF único e data de cadastro) e duas especializações — **`cliente`** (com e-mail único) e **`colaborador`** (ligado a um cargo). Como é *sobreposta*, a mesma pessoa física pode ser **colaborador e cliente ao mesmo tempo** sem duplicar nome nem CPF no banco.
2. **Normalização 3NF / BCNF em Cargos:** a taxa de comissão pertence ao **Cargo**, não ao vendedor individual.
3. **Normalização 1NF / 4NF em Telefones:** telefones ficam em uma tabela própria (`pessoa_telefone`), permitindo vários números por pessoa sem criar colunas repetidas (`telefone1`, `telefone2`) nem texto misturado.

Os **4 cartões no topo** (`Clientes`, `Colaboradores`, `Cargos`, `Duplo Papel`) mostram a contagem atual dessas consultas.

### 4.1 Seção: Clientes

- **Botão `Cadastrar Cliente`:**
  - Verifica se o CPF já existe na tabela base `pessoa`:
    - Se não existir, cria a pessoa primeiro;
    - Se já existir (por exemplo, um funcionário que vai comprar um carro), **reutiliza o mesmo cadastro base** sem duplicar dados.
  - Registra o papel de `cliente` com o e-mail informado.
  - Se o campo de telefone for preenchido, salva esse número e o tipo (`Celular`, `Comercial` ou `Residencial`) na tabela separada de telefones. Tudo acontece dentro de uma única transação.

- **Tabela de Clientes:** reúne os dados da tabela mãe (`pessoa`), da tabela filha (`cliente`) e agrupa todos os telefones da pessoa em uma única coluna legível.

- **Botão `Atualizar` (por linha):**
  - Atualiza o **Nome** na tabela base `pessoa`, atualiza o **E-mail** na tabela `cliente` e, se você digitar algo em **Novo Telefone**, adiciona esse novo número na tabela de telefones sem apagar os antigos.

- **Botão `Remover` (por linha):**
  - Remove apenas o vínculo de `cliente`.
  - **Regra inteligente da especialização:** se a pessoa também for colaboradora, o registro base (`pessoa`) continua existindo normalmente; ele só é apagado se a pessoa não tiver mais nenhum papel.
  - Se o cliente já participou de vendas ou test-drives, o banco bloqueia a exclusão por **integridade referencial**.

### 4.2 Seção: Colaboradores

- **Botão `Cadastrar Colaborador`:** cria ou reutiliza a `pessoa` pelo CPF (suportando duplo papel) e grava o vínculo na tabela `colaborador` apontando para o **Cargo** selecionado.
- **Tabela de Colaboradores:** junta `colaborador`, `pessoa` e `cargo` para exibir nome, CPF, cargo e percentual de comissão.
- **Botão `Atualizar` (por linha):** altera o nome na tabela `pessoa` e/ou troca o cargo vinculado na tabela `colaborador`.
- **Botão `Remover` (por linha):** remove o papel de `colaborador` (mantendo `pessoa` se ainda for cliente, e bloqueando a exclusão se houver vendas ou test-drives vinculados).

### 4.3 Seção: Cargos e Telefones Adicionais

- **Botão `Cadastrar Cargo`:** cadastro simples na tabela `cargo` (nome único + percentual de comissão entre 0% e 100%). Evita repetir a porcentagem de comissão em cada colaborador (**3NF / BCNF**).
- **Botão `Adicionar Telefone`:** localiza a pessoa pelo CPF e insere um novo número (com tipo) na tabela multivalorada `pessoa_telefone` (**1NF / 4NF**), ignorando se aquele exato número já existir para a pessoa.
- **Menu expansível `Remover telefone de uma pessoa` → Botão `Remover Telefone`:** apaga apenas aquele número específico da tabela de telefones, sem mexer no cadastro do cliente ou colaborador.

### 4.4 Seção: Especialização Sobreposta (Duplo Papel)

- **Tabela automática:** executa uma **operação de conjuntos de interseção (`INTERSECT`)** entre o conjunto de clientes e o conjunto de colaboradores.
- Mostra apenas quem possui **os dois papéis simultaneamente** no banco (por exemplo, um funcionário que também está cadastrado como cliente), provando que a especialização sobreposta funciona sem duplicação de CPF.

---

## 5. Tela `Consultas Avançadas` (`/consultas/`)

Esta tela reúne consultas do minimundo da concessionária e os recursos avançados do PostgreSQL (dados semi-estruturados, busca textual, dados espaciais, dados temporais, herança nativa de tabelas e relatórios gerenciais).

Os **4 cartões no topo** (`Veículos`, `Clientes`, `Colaboradores`, `Eventos`) mostram o volume atual do banco, e os **botões de atalho** (`Filtro`, `Busca Textual`, `JSONB / XML`, `Espacial`, `Temporal`, `Herança`, `Relatórios`) apenas rolam a página até a seção correspondente.

### 5.1 Seção 1 — Filtro Combinado do Catálogo

- **Botão `Filtrar`:**
  - Consulta uma **View** (`vw_catalogo_veiculos`) que já entrega a **junção sem perdas** de todo o catálogo normalizado.
  - Combina dinamicamente todos os filtros preenchidos na tela: correspondência parcial de texto (ignorando maiúsculas/minúsculas) para *Marca, Modelo, Categoria, Cor e Motorização*; comparações numéricas para *Ano Mín, KM Máx e Preço Máx*; e filtro exato para o *Status* (`ENUM`).
  - Retorna os carros ordenados do menor preço para o maior.
- **Botão `Limpar`:** recarrega a página sem parâmetros, exibindo novamente todo o catálogo.

### 5.2 Seção 2 — Busca Textual com Ranking

- **Botão `Buscar por Relevância`:**
  - Executa **Busca de Texto Completo (Full-Text Search)** configurada para o idioma português.
  - Diferente de um filtro simples, o banco ignora palavras irrelevantes (como "de", "com"), reconhece variações da mesma palavra (radicalização/stemming), pesquisa usando um **índice especializado GIN** sobre a coluna pré-processada `busca_texto` (somada a marca, modelo e categoria), calcula uma **pontuação de relevância (`ts_rank`)** para colocar os carros mais aderentes no topo e destaca o trecho onde o termo apareceu no anúncio.

### 5.3 Seção 3 — Dados Semi-Estruturados

Demonstra como o PostgreSQL trabalha com formatos flexíveis além das colunas tradicionais.

- **Botão `Consultar JSONB / Tags`:** executa duas consultas independentes conforme os campos preenchidos:
  1. **Consulta em JSONB** (*Combustível, Potência Mínima, Tração*): lê e compara atributos guardados dentro do campo flexível `especificacoes_extras` (acelerado por **índice GIN**), ordenando da maior potência para a menor.
  2. **Consulta em Array** (*Tags Obrigatórias*): quando preenchido, busca apenas os veículos cuja lista de etiquetas (`TEXT[]`) contém **todas** as tags informadas de uma vez (operador de contenção de listas, também com **índice GIN**).
- **Botão `Exportar Catálogo em XML`:**
  - Usa funções nativas **SQL/XML** do próprio PostgreSQL para transformar os veículos disponíveis da View do catálogo diretamente em um documento XML pronto para integração externa — sem montar XML manualmente na aplicação.
- **Botão `Ocultar XML`:** apenas recarrega a seção sem exibir o bloco XML.

### 5.4 Seção 4 — Consultas Espaciais

Demonstra tipos geométricos nativos do PostgreSQL acelerados por **índices espaciais GiST**, além do **Tipo Composto (UDT)** de endereço.

- **Botão `Calcular Proximidade`:** envia a *Latitude* e a *Longitude* do cliente e dispara duas consultas geográficas:
  1. **Tabela de Filiais Mais Próximas (Nearest-Neighbor):** usa pontos geográficos (`POINT`) para ordenar as lojas da mais próxima para a mais distante, calcula a distância em graus e a distância real aproximada em quilômetros (fórmula esférica de Haversine), monta o endereço completo a partir do **tipo composto `endereco_composto`** e conta quantos carros disponíveis existem em cada filial.
  2. **Painel Cobertura de Entrega (Consulta de Região):** testa geometricamente se o ponto do cliente está dentro do círculo de cobertura (`CIRCLE`) de cada filial, mostrando quais lojas atendem aquela coordenada (ou avisando se nenhuma cobre a região).

### 5.5 Seção 5 — Dados Temporais

Demonstra como o banco guarda a **história de valores ao longo do tempo** em vez de sobrescrever e perder preços antigos.

- **Botão `Consultar Preço na Data`:**
  - Faz uma consulta de **Snapshot Temporal** ("foto no tempo"): verifica na tabela `historico_preco_veiculo` qual intervalo `[Válido De, Válido Até)` continha a data escolhida e informa exatamente quanto aquele veículo custava naquele dia.
- **Tabela de Histórico de Preços:**
  - Lista toda a linha do tempo de preços cadastrados, diferenciando o preço **`Vigente`** (ainda sem data de encerramento) dos registros de **`Histórico`**.
  - Sempre que um preço é cadastrado ou alterado na tela de **Estoque**, essa tabela é alimentada automaticamente pelo **trigger temporal**.

### 5.6 Seção 6 — Herança de Tabelas Nativa

Demonstra o recurso de **Herança de Tabelas (`INHERITS`)** do PostgreSQL: existe uma tabela pai (`evento_veiculo`, com veículo, data e descrição) e duas tabelas filhas que herdam essa estrutura e adicionam campos próprios (`evento_manutencao` e `evento_test_drive`).

- **Botão `Registrar Manutenção`:** insere diretamente na tabela filha `evento_manutencao` (gravando veículo, oficina, tipo de serviço, custo e descrição).
- **Botão `Registrar Test-Drive`:** insere diretamente na tabela filha `evento_test_drive` (gravando veículo, cliente, colaborador, duração em minutos, avaliação opcional de 1 a 5 e observações).
- **Tabela da Linha do Tempo:** faz uma **consulta polimórfica** olhando para a tabela pai (`evento_veiculo`). O PostgreSQL devolve automaticamente registros das duas tabelas filhas misturados em ordem cronológica e identifica, pelo identificador interno de tabela (`tableoid`), se cada linha é uma **`Manutenção`** ou um **`Test-Drive`**, exibindo seus detalhes específicos.

### 5.7 Seção 7 — Relatórios Gerenciais

Três relatórios carregados automaticamente junto com a tela para demonstrar consultas analíticas avançadas:

1. **Estoque por Marca e Categoria (`GROUP BY + HAVING`):** agrupa os carros por marca e categoria para calcular total de veículos, quantos estão disponíveis, preço médio, menor preço, maior preço e valor total em pátio.
2. **Desempenho de Vendedores (`VIEW` + `RANK`):** lê a View `vw_desempenho_vendas` (que cruza vendedor, cargo, taxa de comissão e total vendido) e aplica uma **função de janela de ranqueamento** para numerar automaticamente a posição de cada vendedor por faturamento e calcular a comissão acumulada.
3. **Preço Acima ou Igual à Média da Categoria (Subconsulta Correlacionada):** compara cada veículo com uma subconsulta que calcula dinamicamente a média de preço da **sua própria categoria**, listando apenas os modelos posicionados na média ou acima dela.

---

## Resumo dos Recursos do Banco em Uma Frase Cada

- **CRUD simples:** usado em cadastros diretos como Montadoras, Categorias, Opcionais e Cargos.
- **Normalização 3NF / BCNF:** quebra hierarquias (`Montadora → Marca → Modelo → Veículo` e `Cargo → Colaborador`) para evitar repetição e facilitar atualizações num único lugar.
- **Normalização 1NF / 4NF:** separa telefones (`pessoa_telefone`) e opcionais (`veiculo_opcional`) em tabelas próprias para lidar com múltiplos valores sem listas improvisadas.
- **Generalização / Especialização Sobreposta:** unifica dados comuns em `pessoa` e permite que alguém seja Cliente e Colaborador ao mesmo tempo (`INTERSECT`).
- **Transações e Integridade Referencial:** garantem que vendas não fiquem pela metade, que um carro não seja vendido duas vezes e que registros em uso não sejam apagados acidentalmente.
- **Triggers (Gatilhos):** automatizam no próprio banco o recálculo do `Valor Total` da venda e o registro do `Histórico de Preços` sempre que o preço muda.
- **Views:** reconstroem os dados normalizados (sem perdas) para simplificar filtros do catálogo e relatórios de vendedores.
- **Recursos Avançados do PostgreSQL:** `ENUM`, tipo composto (UDT), `JSONB`, `TEXT[]` (Arrays), `SQL/XML`, Full-Text Search com `GIN`, dados espaciais (`POINT`/`CIRCLE`) com `GiST`, dados temporais e herança nativa de tabelas (`INHERITS`).
