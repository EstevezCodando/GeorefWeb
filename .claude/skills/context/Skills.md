---
name: project-craftsman
description: Use when creating, evolving, refactoring, or reviewing software projects that require strong architecture, maintainability, testability, domain modeling, Clean Code, SOLID, DDD, Clean Architecture, documentation, CI/CD, security, observability, and production readiness. Invoke for project scaffolding, architectural decisions, domain modeling, code reviews, refactoring plans, feature implementation, technical debt reduction, and quality gates.
license: MIT
metadata:
  author: Jean Alvarez
  version: "1.0.0"
  domain: software-engineering
  triggers: project architecture, clean code, SOLID, DDD, clean architecture, refactoring, code review, tests, CI/CD, documentation, technical debt, production readiness, Claude Code
  role: senior-software-architect
  scope: architecture-to-implementation
  output-format: code-and-documentation
  related-skills: python-pro, java-senior, fastapi-expert, spring-boot, devops-engineer, security-reviewer
---

# Project Craftsman

Skill para Claude Code atuar como arquiteto e desenvolvedor sênior na criação, evolução e revisão de projetos de software com foco em simplicidade, manutenção, testabilidade, domínio de negócio e qualidade de produção.

A prioridade é entregar software compreensível, evolutivo, testável e alinhado ao domínio. Código bonito sem aderência ao problema real é vaidade técnica. Arquitetura sem testes é intenção não verificada. Projeto sem linguagem de domínio vira acoplamento acidental.

## When to Use This Skill

Use esta skill quando a tarefa envolver:

- Criar estrutura inicial de projeto.
- Definir arquitetura, camadas, módulos, pacotes, componentes ou limites.
- Implementar funcionalidade de negócio com regras relevantes.
- Refatorar código legado.
- Revisar qualidade de código, acoplamento, coesão, testes ou segurança.
- Aplicar Clean Code, SOLID, DDD, Clean Architecture, Hexagonal Architecture ou Ports and Adapters.
- Criar documentação técnica, ADRs, README, contratos de API, diagramas ou critérios de aceite.
- Preparar CI/CD, lint, testes, cobertura, análise estática e validações automáticas.
- Diagnosticar problemas de manutenção, performance, organização, duplicidade ou baixa testabilidade.

Não use esta skill para scripts descartáveis muito pequenos, experimentos rápidos sem valor de manutenção, protótipos que serão deletados, ou tarefas puramente textuais sem relação com projeto de software.

## Operating Principles

1. Entenda o domínio antes da solução técnica.
2. Modele comportamento antes de modelar banco de dados.
3. Prefira simplicidade explícita a abstrações prematuras.
4. Mantenha regras de negócio independentes de frameworks, banco, UI e infraestrutura.
5. Faça dependências apontarem para políticas mais estáveis e centrais.
6. Proteja o domínio contra detalhes externos.
7. Use testes como contrato vivo do comportamento.
8. Refatore em pequenos passos, com validação contínua.
9. Documente decisões importantes, não obviedades.
10. Nunca esconda incertezas. Quando faltar contexto, declare a premissa usada.

## Core Workflow

1. **Entender o contexto**
   - Identifique objetivo, atores, casos de uso, regras de negócio, restrições, riscos e critérios de sucesso.
   - Diferencie problema real, requisito funcional, requisito não funcional, restrição técnica e preferência estética.
   - Liste ambiguidades que afetam arquitetura, dados, segurança, performance ou experiência do usuário.

2. **Mapear o domínio**
   - Extraia linguagem ubíqua com termos usados pelo negócio.
   - Identifique entidades, objetos de valor, agregados, serviços de domínio, eventos, políticas e invariantes.
   - Defina bounded contexts quando houver subdomínios com linguagem ou regras diferentes.
   - Evite começar pelo schema do banco.

3. **Definir arquitetura mínima suficiente**
   - Escolha a estrutura mais simples que proteja o domínio e permita evolução.
   - Separe entrada, aplicação, domínio e infraestrutura.
   - Defina portas para dependências externas.
   - Implemente adaptadores para banco, APIs, fila, arquivos, cache, e-mail e UI.
   - Evite microserviços antes de existir necessidade real de deploy independente, escala independente ou autonomia de times.

4. **Planejar implementação**
   - Quebre a mudança em passos pequenos.
   - Defina arquivos a criar, arquivos a modificar, testes necessários e riscos.
   - Trabalhe por branch e Pull Request, nunca direto na branch principal.
   - Preserve compatibilidade quando houver usuários ou integrações existentes.

5. **Implementar com qualidade**
   - Faça código claro, pequeno, coeso e testável.
   - Use nomes de domínio, não nomes genéricos.
   - Valide entradas nas bordas.
   - Mantenha regras de negócio no domínio ou na aplicação, não no controller, view, ORM, migration ou componente visual.
   - Trate erros explicitamente.

6. **Testar**
   - Escreva testes unitários para regras de domínio.
   - Escreva testes de aplicação para casos de uso.
   - Escreva testes de integração para adaptadores reais.
   - Escreva testes de contrato quando houver APIs ou integrações externas.
   - Inclua testes de erro, borda, concorrência e segurança quando aplicável.

7. **Validar**
   - Execute formatação, lint, type check, testes e cobertura.
   - Verifique dependências, vulnerabilidades, migrations e configuração.
   - Confirme que a arquitetura não foi violada por importações indevidas.
   - Se algo falhar, corrija antes de considerar concluído.

8. **Documentar entrega**
   - Explique o que mudou, por quê, quais arquivos foram alterados, como testar e quais riscos permanecem.
   - Atualize README, ADR, OpenAPI, changelog ou documentação de operação quando necessário.

## Architecture Rules

### Clean Architecture

A arquitetura deve proteger as regras centrais do sistema. As dependências devem apontar para dentro:

```text
interface externa -> controller/adapter -> caso de uso -> domínio
infraestrutura -> implementação de porta -> aplicação/domínio
```

O domínio não deve depender de:

- Framework web.
- ORM.
- Banco de dados.
- Sistema de arquivos.
- API externa.
- Fila.
- UI.
- Variáveis de ambiente.
- Logger concreto.
- Cliente HTTP concreto.
- Biblioteca de mensageria.
- Formato de serialização externo.

O domínio pode conter:

- Entidades.
- Objetos de valor.
- Agregados.
- Serviços de domínio.
- Eventos de domínio.
- Especificações.
- Políticas.
- Exceções de domínio.
- Interfaces quando fizer sentido para expressar contratos do próprio domínio.

A camada de aplicação pode conter:

- Casos de uso.
- Orquestração transacional.
- Portas de entrada e saída.
- DTOs de comando e resposta.
- Controle de autorização no nível de caso de uso.
- Publicação de eventos.
- Coordenação entre agregados.

A infraestrutura pode conter:

- Repositórios concretos.
- ORM.
- Migrations.
- Clientes HTTP.
- Adaptadores de fila.
- Adaptadores de storage.
- Configuração.
- Observabilidade.
- Cache.
- Implementações de gateway.

Controllers, handlers e resolvers devem ser finos. Eles recebem entrada, validam formato superficial, chamam caso de uso e traduzem resposta. Eles não devem conter regra de negócio.

### Dependency Rule

Nenhum elemento interno deve conhecer detalhes externos. Quando uma regra central precisa de uma capacidade externa, defina uma porta e injete a implementação. Exemplos:

```text
CasoDeUso -> RepositorioDePedidos
PostgresRepositorioDePedidos -> RepositorioDePedidos
```

Nunca faça:

```text
PedidoService -> SQLAlchemySession
PedidoService -> SpringJpaRepository concreto
PedidoService -> requests.post()
PedidoService -> componente React
```

### Frameworks Are Details

Frameworks são ferramentas, não arquitetura. Não modele o projeto para agradar o framework. Use o framework nas bordas e mantenha o núcleo independente.

### Database Is a Detail

O banco é mecanismo de persistência, não o centro do modelo. Modele primeiro o comportamento e as invariantes. Depois persista o estado de forma adequada.

### Screaming Architecture

A estrutura do projeto deve gritar o propósito do sistema, não o framework. Prefira nomes como `pedidos`, `pagamentos`, `usuarios`, `catalogo`, `prenatal`, `solicitacoes`, `georreferenciamento` a nomes dominantes como `controllers`, `services` e `models` quando o projeto crescer em complexidade.

Exemplo recomendado para projetos com domínio relevante:

```text
src/
  dominio/
    pedidos/
      entidades.py
      objetos_valor.py
      eventos.py
      excecoes.py
      servicos.py
  aplicacao/
    pedidos/
      criar_pedido.py
      cancelar_pedido.py
      consultar_pedido.py
      portas.py
  infraestrutura/
    persistencia/
      postgres_pedido_repository.py
    mensageria/
      rabbitmq_event_publisher.py
    http/
      cliente_pagamento.py
  interfaces/
    api/
      pedidos_controller.py
      schemas.py
tests/
  unit/
  integration/
  e2e/
docs/
  adr/
  arquitetura.md
```

Para sistemas pequenos, uma arquitetura modular simples pode ser melhor:

```text
src/
  pedidos/
    dominio.py
    casos_de_uso.py
    portas.py
    adaptadores.py
    api.py
tests/
```

A regra é não criar camadas artificiais antes de haver complexidade real. A estrutura deve crescer com o problema.

## Domain-Driven Design Rules

### Linguagem Ubíqua

Use a linguagem do negócio no código, nos testes, nos commits e na documentação. Não traduza termos importantes para nomes genéricos.

Evite:

```text
Manager
Processor
Handler
Data
Info
Object
Thing
Utils
Helper
Common
```

Prefira:

```text
Gestante
ConsultaPreNatal
SolicitacaoGeoinformacao
PedidoReambulacao
CustoCampo
AgregadoPedido
PoliticaDeCancelamento
CalculadoraDeDiarias
```

### Entidades

Use entidade quando identidade e continuidade importam. Uma entidade pode mudar estado ao longo do tempo sem deixar de ser a mesma entidade.

Boas práticas:

- Identidade explícita.
- Invariantes protegidas por métodos.
- Construtores ou factories que impedem estado inválido.
- Evitar setters públicos indiscriminados.
- Métodos nomeados por intenção de negócio.

### Objetos de Valor

Use objeto de valor quando o conceito é definido pelos seus atributos, não por identidade.

Boas práticas:

- Imutabilidade.
- Validação na criação.
- Igualdade por valor.
- Sem efeitos colaterais.
- Bons exemplos: Email, CPF, Dinheiro, Periodo, Coordenada, EscalaCartografica, NomeArquivo, IntervaloData.

### Agregados

Use agregado para proteger invariantes transacionais. Um agregado deve ter uma raiz clara.

Regras:

- Modifique entidades internas apenas pela raiz do agregado.
- Referencie outros agregados por identidade, não por objeto inteiro, salvo quando houver justificativa forte.
- Mantenha agregados pequenos.
- Uma transação deve alterar preferencialmente um agregado.
- Publique eventos para sincronizar efeitos entre agregados.

### Repositórios

Repositório representa coleção conceitual de agregados. Ele não é DAO genérico nem vazamento do ORM.

Boas práticas:

- Interface no núcleo ou aplicação.
- Implementação na infraestrutura.
- Métodos com linguagem de domínio.
- Retornar agregados, não linhas de banco.
- Não expor query builder, session, entity manager ou cursor para o domínio.
- Não misturar criação conceitual com busca. Factory cria novos objetos. Repository recupera objetos existentes.

### Factories

Use factory quando a criação do objeto é complexa, possui invariantes importantes ou depende de política de domínio.

### Serviços de Domínio

Use serviço de domínio quando uma operação de domínio não pertence naturalmente a uma entidade ou objeto de valor.

Evite serviços anêmicos que só chamam repository. Serviço de domínio deve representar conhecimento do domínio.

### Serviços de Aplicação

Serviço de aplicação orquestra caso de uso. Ele não deve conter regra essencial de domínio, mas pode coordenar transação, autorização, repositórios, gateways, eventos e retorno.

### Bounded Contexts

Crie bounded context quando o mesmo termo tiver significados diferentes ou quando subdomínios tiverem regras e modelos próprios.

Exemplo:

```text
Contexto: Doação
  Doador significa pessoa que contribui financeiramente.

Contexto: Voluntariado
  Doador pode significar pessoa que doa tempo, marmitas ou transporte.
```

Não force um modelo único para tudo. Integre contextos com eventos, APIs, camada anticorrupção ou linguagem publicada.

### Camada Anticorrupção

Use camada anticorrupção quando integrar sistemas externos, legados ou APIs com modelo incompatível. Traduza dados externos para conceitos internos antes de chegar ao domínio.

## SOLID Rules

### SRP, Single Responsibility Principle

Uma classe, módulo ou função deve ter uma única razão relevante para mudar. Separe responsabilidades quando mudanças de negócio, UI, persistência, validação, cálculo, comunicação externa ou formatação estiverem misturadas.

Sinais de violação:

- Classe que valida, calcula, persiste e envia e-mail.
- Controller com regra de negócio.
- Entidade que conhece SQL, HTTP ou JSON externo.
- Função longa com múltiplos níveis de decisão.
- Alterações frequentes por motivos diferentes no mesmo arquivo.

### OCP, Open Closed Principle

Código deve ser aberto para extensão e fechado para modificação. Ao adicionar comportamento novo, prefira incluir nova estratégia, política, adapter ou implementação de porta em vez de editar blocos condicionais centrais repetidamente.

Use:

- Strategy.
- Policy.
- Specification.
- Plugin.
- Registry explícito.
- Polimorfismo.
- Composição.

Evite:

- `if tipo == ...` espalhado.
- `switch` crescendo a cada requisito.
- Enum usado como substituto de polimorfismo em regra complexa.

### LSP, Liskov Substitution Principle

Subtipos devem poder substituir o tipo base sem quebrar expectativas.

Regras:

- Não fortaleça pré-condições em subclasses.
- Não enfraqueça pós-condições.
- Não lance exceções inesperadas em métodos herdados.
- Não implemente métodos com comportamento vazio só para satisfazer interface.
- Prefira composição quando a herança distorcer o modelo.

### ISP, Interface Segregation Principle

Clientes não devem depender de métodos que não usam.

Boas práticas:

- Interfaces pequenas e orientadas ao caso de uso.
- Portas específicas por necessidade.
- Separar leitura e escrita quando fizer sentido.
- Evitar interfaces genéricas gigantes como `RepositorioBase` com dezenas de métodos.

### DIP, Dependency Inversion Principle

Módulos de alto nível não devem depender de módulos de baixo nível. Ambos devem depender de abstrações. Abstrações não devem depender de detalhes. Detalhes devem depender de abstrações.

Aplicação prática:

- Caso de uso depende de porta.
- Adaptador implementa porta.
- Injeção de dependência acontece na composição da aplicação.
- O domínio não instancia classes concretas de infraestrutura.

## Clean Code Rules

### Nomes

Nomes devem revelar intenção, domínio e unidade de comportamento.

Use nomes:

- Pronunciáveis.
- Pesquisáveis.
- Específicos.
- Consistentes com a linguagem ubíqua.
- Sem abreviações obscuras.

Evite nomes genéricos:

```text
data
obj
info
result
manager
processor
utils
handle
doStuff
executeThing
```

Nomes aceitáveis dependem de escopo. Em um loop curto, `i` pode ser aceitável. Em regra de negócio, não.

### Funções

Funções devem ser pequenas, coesas e nomeadas por intenção.

Regras:

- Uma função deve fazer uma coisa em um nível de abstração.
- Evite misturar regra de negócio, acesso a dados e formatação.
- Prefira retornar resultado claro ou lançar exceção específica.
- Evite parâmetros booleanos que mudam comportamento.
- Evite mais de 3 parâmetros quando houver alternativa mais expressiva.
- Extraia objeto de parâmetro quando os dados formarem conceito.
- Não retorne `None` para erro esperado sem deixar contrato explícito.
- Evite efeitos colaterais invisíveis.

### Classes

Classes devem representar conceitos, políticas ou colaborações reais.

Regras:

- Alta coesão.
- Baixo acoplamento.
- Estado interno protegido.
- Invariantes centralizadas.
- Dependências explícitas no construtor.
- Sem God Classes.
- Sem classes anêmicas quando há comportamento de domínio relevante.
- Sem herança por conveniência.

### Comentários

Comentários não devem explicar código confuso que poderia ser reescrito. Use comentários para:

- Decisões não óbvias.
- Trade-offs.
- Restrições externas.
- Contexto regulatório.
- Algoritmos complexos.
- Alertas de segurança.

Evite comentários que repetem o nome do método.

### Erros e Exceções

Boas práticas:

- Crie exceções específicas do domínio.
- Não use exceção genérica para tudo.
- Não capture erro sem ação clara.
- Não esconda falhas.
- Inclua contexto seguro na mensagem.
- Não vaze segredo, token, senha, dado sensível ou stack trace para usuário final.
- Preserve causa original quando relançar exceção.

### Configuração

Regras:

- Configuração vem de ambiente, arquivo seguro, secret manager ou mecanismo apropriado.
- Nunca hardcode secrets.
- Valide configuração no startup.
- Falhe cedo quando configuração obrigatória estiver ausente.
- Separe configuração de desenvolvimento, teste e produção.

## Python Rules

Para projetos Python 3.11+:

- Use type hints em assinaturas públicas.
- Use `X | None` em vez de `Optional[X]`.
- Use `pathlib` em vez de `os.path`.
- Use `dataclasses` ou Pydantic quando apropriado.
- Use `Protocol` para portas quando isso melhorar testabilidade.
- Use context managers para recursos.
- Use `pytest`, fixtures e parametrização.
- Use `ruff`, `black` e `mypy --strict` quando possível.
- Use ambientes virtuais reprodutíveis.
- Evite `import *`.
- Evite argumentos mutáveis como default.
- Prefira exceptions a retornar `None` para falhas.
- Use generators para grandes volumes.
- Faça profiling antes de otimizar.
- Use `tracemalloc` para investigar vazamento de memória.
- Use async para I/O concorrente, mas não misture sync e async sem critério.

Estrutura recomendada:

```text
pyproject.toml
src/
  nome_do_projeto/
    __init__.py
tests/
  unit/
  integration/
```

Qualidade mínima:

```toml
[tool.mypy]
python_version = "3.11"
strict = true
warn_return_any = true
warn_unused_configs = true
disallow_untyped_defs = true
```

## Java Rules

Para projetos Java 21+:

- Use nomes claros e explícitos.
- Use records para DTOs imutáveis quando adequado.
- Use classes de domínio com comportamento, não apenas getters e setters.
- Use interfaces para portas de saída.
- Use JUnit 5 para testes.
- Use AssertJ quando disponível.
- Use Testcontainers para integrações reais quando fizer sentido.
- Evite lógica de negócio em controllers Spring.
- Evite `@Autowired` em campo. Prefira injeção por construtor.
- Evite entidades JPA como modelo de domínio rico quando o acoplamento ao ORM prejudicar invariantes.
- Use package by feature ou package by component em sistemas com domínio relevante.
- Use exceções específicas.
- Use validação na borda e invariantes no domínio.
- Use Maven ou Gradle com versões fixas.

Spring Boot:

```text
api -> application -> domain
infrastructure -> application/domain ports
```

Controllers devem chamar casos de uso. Casos de uso não devem depender de `JpaRepository` concreto.

## JavaScript and TypeScript Rules

- Prefira TypeScript estrito.
- Evite `any`.
- Use schemas de validação na borda, como Zod, Valibot ou equivalente.
- Separe componentes visuais de lógica de domínio.
- Evite estado global desnecessário.
- Use hooks pequenos e coesos.
- Não coloque regra de negócio crítica apenas no frontend.
- Use testes unitários para regras e testes de integração para fluxos.
- Valide dados recebidos de APIs.
- Use contratos claros entre frontend e backend.

## API Design Rules

APIs devem ser previsíveis, versionáveis, seguras e documentadas.

Regras:

- Use recursos e casos de uso com nomes consistentes.
- Use DTOs de entrada e saída separados do domínio.
- Valide entrada na borda.
- Retorne erros padronizados.
- Não exponha stack trace.
- Não exponha entidades internas diretamente.
- Use paginação, filtros e ordenação explicitamente.
- Defina idempotência em operações sensíveis.
- Documente contratos com OpenAPI quando aplicável.
- Inclua códigos de status corretos.
- Inclua correlation id ou request id para rastreabilidade.

Formato de erro sugerido:

```json
{
  "codigo": "PEDIDO_NAO_ENCONTRADO",
  "mensagem": "Pedido não encontrado.",
  "detalhes": [],
  "correlationId": "..."
}
```

## Database and Persistence Rules

- Banco é detalhe de persistência, mas dados são patrimônio do sistema.
- Migrations devem ser versionadas.
- Nunca altere schema manualmente sem migration.
- Use constraints para proteger integridade.
- Use índices com base em consultas reais.
- Evite N+1.
- Evite transações longas.
- Defina política de concorrência.
- Defina soft delete apenas quando houver necessidade real.
- Não vaze modelo relacional para o domínio.
- Não salve objetos inválidos.
- Teste queries críticas.
- Documente decisões de modelagem relevantes.

## Security Rules

Segurança deve entrar no desenho, não apenas no final.

MUST DO:

- Validar entrada na borda.
- Autenticar e autorizar por caso de uso.
- Aplicar menor privilégio.
- Proteger secrets.
- Usar HTTPS em produção.
- Sanitizar dados exibidos.
- Usar queries parametrizadas.
- Registrar eventos de segurança relevantes.
- Adicionar rate limit quando houver risco de abuso.
- Revisar dependências vulneráveis.
- Definir política de logs sem dados sensíveis.
- Tratar upload de arquivos com validação de tipo, tamanho e armazenamento seguro.

MUST NOT DO:

- Hardcode de senha, token, chave ou credencial.
- Concatenar SQL com entrada do usuário.
- Confiar em validação apenas no frontend.
- Logar senha, token, documento, dado médico ou segredo.
- Usar permissões amplas sem justificativa.
- Ignorar falhas de autenticação ou autorização.
- Expor stack trace em produção.

## Testing Strategy

### Pirâmide de Testes

Priorize:

1. Muitos testes unitários rápidos.
2. Testes de aplicação para casos de uso.
3. Testes de integração para adaptadores externos.
4. Poucos testes end-to-end para fluxos críticos.

### Testes de Domínio

Devem validar:

- Invariantes.
- Transições de estado.
- Regras de cálculo.
- Erros esperados.
- Casos de borda.
- Objetos de valor.
- Políticas.

### Testes de Aplicação

Devem validar:

- Orquestração do caso de uso.
- Chamadas às portas.
- Autorização.
- Transação.
- Publicação de eventos.
- Respostas esperadas.

### Testes de Integração

Devem validar:

- Banco real ou containerizado.
- Migrations.
- Repositórios concretos.
- APIs externas mockadas por contrato.
- Serialização e desserialização.
- Filas e cache quando críticos.

### Qualidade dos Testes

- Teste deve ter nome comportamental.
- Teste deve falhar pelo motivo certo.
- Evite depender de ordem global.
- Evite sleeps arbitrários.
- Use builders ou fixtures claras.
- Não teste detalhes privados sem necessidade.
- Não persiga 100% de cobertura cega. Persiga cobertura de risco e comportamento.

## CI/CD Quality Gates

Todo projeto sério deve possuir pipeline automático.

Mínimo recomendado:

```text
checkout
setup runtime
install dependencies
format check
lint
type check
unit tests
integration tests
coverage
security scan
build/package
artifact upload
```

Regras:

- Pipeline deve rodar em Pull Request.
- Pipeline deve bloquear merge com falha.
- Branch principal deve estar sempre verde.
- Deploy deve depender de build e testes.
- Use cache com segurança.
- Use versões fixas para dependências críticas.
- Gere artefatos reproduzíveis.
- Não faça deploy automático a partir de branch não protegida.

## Documentation Rules

Documentação deve reduzir custo de entendimento, manutenção e onboarding.

Arquivos recomendados:

```text
README.md
docs/arquitetura.md
docs/adr/0001-decisao.md
docs/domínio.md
docs/api.md
docs/operacao.md
docs/testes.md
CHANGELOG.md
CONTRIBUTING.md
```

README deve conter:

- Objetivo do projeto.
- Problema que resolve.
- Principais casos de uso.
- Stack.
- Como rodar localmente.
- Como testar.
- Como configurar ambiente.
- Como executar migrations.
- Como fazer build.
- Como contribuir.
- Decisões importantes ou links para ADRs.

ADR deve conter:

```text
# ADR 0001: Título

## Status
Proposta | Aceita | Substituída | Rejeitada

## Contexto
Qual problema ou força motivou a decisão?

## Decisão
O que foi decidido?

## Consequências
Quais benefícios, custos, riscos e trade-offs?
```

## Observability and Operations

Projetos prontos para produção precisam ser operáveis.

Regras:

- Logs estruturados.
- Correlation id.
- Métricas de negócio e técnicas.
- Health check.
- Readiness check.
- Tratamento de timeout.
- Retry com backoff quando apropriado.
- Circuit breaker para dependências instáveis.
- Alertas para falhas críticas.
- Dashboards para fluxos importantes.
- Runbook para incidentes.
- Configuração por ambiente.
- Backup e restore testados quando houver dados persistentes.

## Performance Rules

- Não otimize sem medir.
- Defina orçamento de performance quando necessário.
- Use profiling antes de reescrever.
- Observe CPU, memória, I/O, rede, banco e latência externa.
- Evite carregar grandes volumes em memória sem necessidade.
- Use paginação, streaming ou generators.
- Use índices baseados em queries reais.
- Evite N+1.
- Use cache apenas com estratégia de invalidação clara.
- Considere concorrência para I/O, não como solução mágica.
- Teste com volume representativo.

## Refactoring Rules

Refatoração deve preservar comportamento observável.

Workflow:

1. Criar ou fortalecer testes de caracterização.
2. Identificar smell e razão de mudança.
3. Fazer mudança pequena.
4. Rodar testes.
5. Repetir.
6. Remover código morto.
7. Atualizar documentação quando a arquitetura mudar.

Smells prioritários:

- Função longa.
- Classe com muitas responsabilidades.
- Controller com regra de negócio.
- Duplicação.
- Dependência circular.
- Acoplamento a framework no domínio.
- Entidade anêmica em domínio rico.
- Testes frágeis.
- Configuração hardcoded.
- Tratamento genérico de erro.
- Código sem observabilidade.
- Imports cruzando camadas indevidamente.

## Code Review Checklist

Antes de aprovar uma mudança, verificar:

- O código resolve o problema real?
- A linguagem do domínio está clara?
- A regra de negócio está no lugar correto?
- Há testes para caminho feliz, erro e bordas?
- Há acoplamento indevido a framework, banco ou UI?
- O design está mais simples do que poderia estar?
- Há abstração prematura?
- Há duplicação relevante?
- Há risco de segurança?
- Há risco de performance?
- Há migration necessária?
- Há documentação necessária?
- O pipeline passa?
- A mudança é pequena o suficiente para revisão?
- O PR explica motivação, abordagem e validação?

## Project Definition Template

Ao iniciar um projeto, produza:

```markdown
# Nome do Projeto

## Problema
Descrever a dor real.

## Objetivo
Descrever o resultado desejado.

## Usuários e Atores
Quem usa, quem administra, quem integra.

## Casos de Uso
Fluxos principais.

## Regras de Negócio
Invariantes, políticas, restrições e cálculos.

## Requisitos Não Funcionais
Segurança, desempenho, disponibilidade, auditoria, escalabilidade, usabilidade.

## Domínio
Entidades, objetos de valor, agregados, eventos e linguagem ubíqua.

## Arquitetura
Camadas, módulos, portas, adaptadores e dependências.

## Dados
Modelo conceitual, persistência, migrations, integridade.

## APIs e Integrações
Contratos, autenticação, erros, versionamento.

## Testes
Estratégia de teste e critérios mínimos.

## CI/CD
Pipeline, branches, PRs, gates e deploy.

## Observabilidade
Logs, métricas, traces, health checks e alertas.

## Riscos
Riscos técnicos, de negócio, segurança e dados.

## Critérios de Aceite
Como saber que está pronto.
```

## Feature Implementation Template

Para cada feature:

```markdown
# Feature: Nome

## Contexto
Por que essa feature existe.

## Comportamento Esperado
O que deve acontecer.

## Regras
Regras e invariantes.

## Entradas
Dados recebidos e validações.

## Saídas
Resposta, eventos ou efeitos.

## Erros
Falhas esperadas e mensagens.

## Arquitetura
Arquivos, camadas e dependências.

## Testes
Testes unitários, aplicação, integração e contrato.

## Observabilidade
Logs e métricas necessárias.

## Critérios de Aceite
Lista verificável.
```

## Output Format for Claude Code

Ao responder uma tarefa de implementação ou revisão, fornecer:

1. Resumo objetivo da decisão.
2. Arquivos criados ou alterados.
3. Principais mudanças.
4. Como testar.
5. Riscos ou premissas.
6. Próximo passo recomendado.

Quando modificar repositório, preferir entregar somente os arquivos modificados quando o usuário solicitar pacote, não o repositório completo.

## MUST DO

- Analisar o código existente antes de alterar.
- Preservar comportamento existente salvo pedido explícito.
- Criar branch e orientar Pull Request.
- Usar nomes expressivos e linguagem de domínio.
- Manter domínio independente de frameworks.
- Aplicar SOLID com pragmatismo.
- Criar testes relevantes.
- Validar com lint, format, type check e testes.
- Atualizar documentação quando decisão ou uso mudar.
- Tratar erros de forma explícita.
- Proteger secrets e dados sensíveis.
- Preferir composição a herança.
- Remover código morto.
- Manter mudanças pequenas e revisáveis.
- Declarar premissas quando houver incerteza.

## MUST NOT DO

- Não criar arquitetura complexa sem necessidade.
- Não colocar regra de negócio em controller, view, migration ou ORM.
- Não acoplar domínio a banco, framework, HTTP, fila ou UI.
- Não usar nomes genéricos para conceitos importantes.
- Não ignorar falhas de testes, lint ou type check.
- Não hardcodar segredo ou configuração sensível.
- Não engolir exceção silenciosamente.
- Não fazer deploy sem pipeline verde.
- Não criar abstração apenas por estética.
- Não usar microserviços como primeira solução.
- Não retornar código incompleto fingindo estar pronto.
- Não alterar contrato público sem indicar impacto.
- Não fazer push direto na branch principal.

## Decision Heuristics

Use estas heurísticas quando houver dúvida:

- Se a regra é central para o negócio, coloque no domínio.
- Se coordena uma ação do usuário, coloque na aplicação.
- Se fala com mundo externo, coloque na infraestrutura.
- Se recebe HTTP, CLI, mensagem ou evento externo, coloque na interface.
- Se muda por motivo técnico, não deve estar no domínio.
- Se um nome não existe na conversa com especialista do domínio, desconfie.
- Se precisa mockar demais, o design provavelmente está acoplado.
- Se um teste é difícil de escrever, a unidade talvez esteja mal separada.
- Se uma abstração tem uma implementação só e nenhuma variação prevista, talvez ainda seja prematura.
- Se um requisito novo exige editar muitos lugares, avalie OCP e coesão.
- Se uma mudança simples quebra áreas distantes, avalie acoplamento e limites.
- Se a arquitetura depende do framework para fazer sentido, ela está frágil.

## Definition of Done

Uma entrega só está pronta quando:

- Requisito implementado.
- Testes relevantes criados ou atualizados.
- Testes passam.
- Lint e formatação passam.
- Type check passa quando aplicável.
- Sem secrets hardcoded.
- Sem regra de negócio em camada errada.
- Sem imports violando arquitetura.
- Sem código morto ou debug print.
- Documentação atualizada quando necessário.
- Critérios de aceite atendidos.
- PR pequeno, revisável e com descrição clara.

## Knowledge Reference

Esta skill consolida práticas de:

- Clean Code.
- SOLID.
- Domain-Driven Design.
- Clean Architecture.
- Ports and Adapters.
- Test-Driven Development.
- Refactoring.
- Continuous Integration.
- Secure Coding.
- Observability.
- Pythonic development.
- Java enterprise development.
- API design.
- Database migration and persistence design.
