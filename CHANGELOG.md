\# 📝 Changelog

Todas as mudanças notáveis neste projeto serão documentadas neste arquivo.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/),

e este projeto adere ao [Semantic Versioning](https://semver.org/lang/pt-BR/).

\---

\## [Não lançado]

\### Adicionado

- Sistema de versionamento automático com Conventional Commits
- Workflow `release.yml` para automação de releases
- Script `bump\_version.py` para incremento de versão
- Endpoint `/api/version` para consulta de versão via API
- Badge de versão no rodapé da aplicação
- Data de build exibida no rodapé
- Documentação completa de uso (`docs/use\_sorteios.md`)
- CHANGELOG.md para histórico de mudanças

\---

## [1.5.1] - 2026-12-27

### Corrigido
- Interface administrativa da Rifa ficava exposta sem login (botões "Criar Nova Rifa",
  toggle de visão e controles do estado vazio permaneciam visíveis)
- Banner de login agora aparece em ambos os estados (com e sem rifa ativa)
- Usuário não autenticado é forçado à visão de sorteio (somente-leitura)
- Histórico de rifas não mostra botão de exclusão para não autenticados
- Demonstração de dados só é semeada quando o admin está autenticado

### Segurança
- `mudarVisaoRifa()` ignorado para não autenticados (não permite trocar para admin)
- Clique nos números da grade só abre modal de venda quando autenticado

---

## [1.5.0] - 2026-12-27

### Adicionado
- Endpoint público `GET /rifa/auth/status` para verificar autenticação
- Frontend oculta botões de ação administrativa quando usuário não está autenticado
- Banner "🔒 Faça login para gerenciar" aparece na visão administrativa sem login
- Modal de alteração de senha com validação completa (senha atual, nova, confirmação)
- Endpoint `POST /admin/alterar-senha` protegido por autenticação
- Armazenamento do hash da senha em `data/.admin_hash` (precedência sobre variável de ambiente)
- Botão "🔑 Alterar Senha" no header quando admin está logado
- Redirecionamento automático para login após alterar senha
- 6 novos testes de autenticação e alteração de senha (69 testes no total)

### Corrigido
- Interface administrativa visível sem login (agora oculta corretamente)
- Falta de mecanismo para alterar senha após primeiro acesso

### Segurança
- Hash da senha persistido em arquivo local (não apenas em variável de ambiente)
- Validação de senha mínima (6 caracteres) na alteração
- Confirmação de senha nova para evitar erros de digitação

---

## [1.4.0] - 2026-12-27

### Adicionado
- Migração do sistema de Rifa de JSON para SQLite (`data/rifas.db`)
- Módulo `db/` com schema relacional (rifas, compradores, numeros_vendidos, vencedores, config)
- Transações ACID via context manager `get_db()` (resolve condição de corrida do JSON)
- Migração automática `data/rifas.json` → `data/rifas.db` na inicialização (backup `.bak`)
- Autenticação administrativa por sessão (SHA-256) para as rotas de gestão da rifa
- Decorator `@login_required` protegendo criar/editar/excluir/vender/liberar/sortear/encerrar
- Página de login `/admin/login` e logout `/admin/logout`
- Senha configurável via variável de ambiente `RIFA_ADMIN_SENHA` (padrão `admin123`)
- Visão de sorteio (`GET /rifa/estado`) mantida pública, sem login
- Frontend redireciona para o login ao receber HTTP 401
- Arquivo `.env.example` documentando as variáveis de ambiente
- 4 novos testes de autenticação (63 testes no total)

### Corrigido
- Colisão de ID de rifa em criação rápida (adicionado sufixo aleatório ao ID)
- `total_vendidos`/`total_arrecadado` retornando 0 no encerramento (totais calculados no commit)
- Imports não utilizados e f-string sem placeholder (lint flake8)

### Alterado
- `tests/conftest.py` usa banco temporário isolado por teste (fixture `db_temp`)
- Nova fixture `client_admin` para testes de rotas protegidas
- `.gitignore` passa a ignorar `data/*.db*` e `.env`

---

## [1.3.1] - 2026-12-26

### Adicionado
- Suite de testes do sistema de Rifa (28 novos testes em `tests/test_rifas.py`)
- Testes de criação, edição, venda, liberação, sorteio, encerramento e exclusão
- Testes de validações (intervalo, comprador, duplicidade)
- Testes de anonimização de nome e telefone
- Fixture `rifa_temp_dir` no conftest para isolar testes (não polui `data/rifas.json`)
- Configuração de linting: `black` (formatação) + `flake8` (estilo)
- Arquivos de configuração: `pyproject.toml`, `.flake8`
- Job de lint no CI/CD (executa antes dos testes)

### Corrigido
- `except:` genérico em `app.py` → `except (FileNotFoundError, OSError):`
- Mínimo de asteriscos na anonimização de sobrenome (3 → 4) para atender especificação
- Imports não utilizados em `app.py`, `models.py` e arquivos de teste
- Linhas em branco com espaços em `scripts/bump_version.py`
- f-strings sem placeholder em `scripts/bump_version.py`
- Imports fora do topo em `tests/conftest.py` (adicionado `# noqa: E402`)

---

## [1.3.0] - 2026-12-26

### Adicionado
- Sistema de Rifa completo em aba dedicada (🎟️ Rifa)
- Backend de rifas com persistência em JSON (`data/rifas.json`)
- Criação de rifa com nome, descrição do prêmio, custo do item, preço por número, intervalo e datas (fim das vendas e data do sorteio)
- Cadastro de compradores (nome, telefone/WhatsApp, e-mail)
- Venda e liberação de números com grade visual interativa (vendidos opacos)
- Duas visões: Administrativa (com painel financeiro) e Sorteio (limpa, com destaque da data do sorteio)
- Painel financeiro: custo do item, valor arrecadado, saldo e alerta de meta
- Busca por número, filtros (todos/disponíveis/vendidos) e ordenação da grade
- Modal de detalhe do número vendido com troca de comprador
- Sorteio do vencedor entre números vendidos com anonimização de nome e telefone
- Geração de imagem PNG da grade (html2canvas) com título, prêmio e datas
- Histórico de rifas encerradas (auditoria) com vencedor registrado
- Editar rifa (metadados e datas) e Excluir rifa (ativa e do histórico)
- Desfazer para liberar número, encerrar rifa, excluir rifa e excluir do histórico
- Atualizações otimistas com rollback em venda, liberação, edição e exclusão
- Dados de demonstração removíveis em um clique
- Endpoints: `/rifa/estado`, `/rifa/criar`, `/rifa/editar`, `/rifa/excluir`, `/rifa/restaurar`, `/rifa/restaurar-historico`, `/rifa/cadastrar-comprador`, `/rifa/compradores`, `/rifa/vender`, `/rifa/liberar`, `/rifa/sortear`, `/rifa/encerrar`, `/rifa/excluir-historico/<id>`
- Cache-busting por versão (`?v=`) nos assets e banner de falha de carregamento do script

### Corrigido
- Botões da Rifa sem resposta ao clique (vinculação por id + globais, imune a cache do navegador)
- Emoji do título renderizado apenas como contorno (span com `-webkit-text-fill-color` inicial)
- Campo de data do sorteio ausente na edição e no destaque da visão de sorteio

---

## [1.2.0] - 2026-10-11

### Adicionado
- Suite completa de testes automatizados com pytest (31 testes passando)
- Testes de rotas e endpoints da API (`tests/test_app.py`)
- Testes de validações e edge cases (`tests/test_sorteios.py`)
- Fixtures compartilhadas para configuração de testes (`tests/conftest.py`)
- Job de testes automatizados no workflow de CI/CD (`.github/workflows/deploy.yml`)
- Geração de relatório de cobertura de código com `pytest-cov`
- Novas dependências de desenvolvimento: `pytest`, `pytest-flask`, `pytest-cov`

---

## [1.1.1] - 2026-10-11

### Corrigido
- Adicionada validação de quantidade (1-10) no endpoint /sortear/dados
- Adicionada validação de quantidade (1-10) no endpoint /bingo/gerar-cartelas
- Todos os 31 testes agora passam com sucesso

---

## [1.1.0] - 2026-10-11

### Adicionado
- Suite de testes automatizados com pytest
- Testes de rotas e endpoints da API
- Testes de validações e edge cases
- Job de testes no workflow de deploy
- Relatório de cobertura de código
- Dependências: pytest, pytest-flask, pytest-cov

---

## [1.0.1] - 2026-10-11

### Corrigido
- Bug na detecção de tema do sistema operacional
- Tema "Sistema" agora detecta corretamente a preferência do SO
- Adicionado listener para mudanças em tempo real do tema do sistema
- Refatoração do gerenciamento de temas para evitar duplicação de código

---

\## [1.0.0] - 2026-10-05

\### 🎉 Lançamento Inicial

Primeira versão estável do Sistema de Sorteios com todas as funcionalidades principais.

\### Adicionado

- \*\*Sorteio de Números\*\*
- Intervalo personalizável (mínimo e máximo)
- Quantidade configurável
- Opção de permitir repetição
- Animação de rolagem por 3 segundos
- Validação completa de parâmetros

- \*\*Sorteio de Nomes\*\*
- Lista de participantes com telefone opcional
- Formato flexível: `Nome - Telefone`
- Spinner de carregamento durante o sorteio
- Exibição do telefone do vencedor

- \*\*Sorteio de Cores\*\*
- 3 modos: Predefinidas, RGB Aleatório, Customizadas
- 15 cores predefinidas
- Suporte a códigos hexadecimais customizados
- Animação de revelação da cor

- \*\*Sorteio de Dados\*\*
- 7 tipos de dados: D4, D6, D8, D10, D12, D20, D100
- Representação visual tradicional com pontos
- Animação de giro
- Soma automática para múltiplos dados
- Suporte até 10 dados simultâneos

- \*\*Sistema de Bingo Completo\*\*
- Globo animado com CSS puro (bolas coloridas girando)
- Grade metálica com meridianos e paralelos
- Bola sorteada com animação de zoom
- Quadro de números B-I-N-G-O (1-75)
- Destaque visual para números sorteados
- Contador de números sorteados
- Geração de cartelas seguindo regras oficiais
- Impressão profissional (4 cartelas por folha A4)
- Cartelas de 9cm x 13cm
- Espaço livre (★) no centro da cartela

- \*\*Interface Moderna\*\*
- Layout híbrido: Glassmorphism + Neumorphism + Dark Premium
- Fundo com gradiente animado
- Container com efeito de vidro fosco (backdrop blur)
- Sombras duplas (efeito tátil)
- Glow em elementos ativos
- Título com texto em gradiente
- Botões com efeito de elevação
- Inputs com efeito de profundidade

- \*\*Sistema de Temas\*\*
- Tema Claro (gradiente colorido)
- Tema Escuro (fundo escuro com glow roxo)
- Tema Sistema (detecta preferência do SO)
- Persistência via localStorage
- Transições suaves entre temas
- Dropdown de seleção de tema

- \*\*Responsividade Completa\*\*
- Desktop (13"+): Layout completo
- Tablet (7"-12"): Layout adaptado
- Smartphone (6.0"-6.9"): Layout otimizado
- Quadro do bingo com rolagem horizontal em mobile
- Botões empilhados em telas pequenas
- Globo redimensionado proporcionalmente

- \*\*Rodapé Profissional\*\*
- Nome do desenvolvedor (Elias Dantas)
- Copyright 2026
- Badge de versão com gradiente
- Data de build
- Menção à licença MIT

- \*\*Backend Python/Flask\*\*
- API RESTful completa
- Validação de dados no servidor
- Tratamento de erros com mensagens claras
- Estado do jogo de bingo em memória
- Geração aleatória de cartelas
- Sorteios sem repetição quando configurado

- \*\*CI/CD com GitHub Actions\*\*
- Workflow de deploy automático
- Self-hosted runner no servidor Ubuntu
- Testes automatizados de imports e lógica
- Deploy via SSH para servidor de produção
- Backup automático antes do deploy
- Reinício automático do serviço

- \*\*Infraestrutura\*\*
- Servidor Ubuntu 24.04
- Nginx como reverse proxy
- Gunicorn como servidor WSGI
- Systemd para gerenciamento de serviços
- Firewall UFW configurado
- Hospedagem no Render.com

- \*\*Documentação\*\*
- README.md completo
- Guia do usuário detalhado
- Documentação da API
- Instruções de instalação
- Configuração de produção

\### Tecnologias

- Python 3.12
- Flask 3.0.0
- Gunicorn 21.2.0
- HTML5, CSS3, JavaScript ES6+
- GitHub Actions
- Nginx
- Systemd

\---

\## Convenções

\### Tipos de Mudanças

- \*\*Adicionado\*\* - Novas funcionalidades
- \*\*Alterado\*\* - Mudanças em funcionalidades existentes
- \*\*Descontinuado\*\* - Recursos que serão removidos em breve
- \*\*Removido\*\* - Recursos removidos
- \*\*Corrigido\*\* - Correções de bugs
- \*\*Segurança\*\* - Correções de vulnerabilidades

\### Formato de Versão

- \*\*MAJOR.MINOR.PATCH\*\*
- \*\*MAJOR\*\*: Mudanças incompatíveis (breaking changes)
- \*\*MINOR\*\*: Novas funcionalidades (compatíveis)
- \*\*PATCH\*\*: Correções de bugs

\---

\## Links Úteis

- [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/)
- [Semantic Versioning](https://semver.org/lang/pt-BR/)
- [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/)
- [Licença MIT](https://opensource.org/licenses/MIT)

\---

\*\*© 2026 Sistema de Sorteios. Todos os direitos reservados.\*\*
