# Rotas de publicação e reuso: requisitos do flext-infra

- **Status:** Draft
- **Owner:** operador FLEXT
- **Decision date:** pendente
- **Target phase:** 0.12.x (integração `0.12.0-dev`)
- **PRD pai:** [hierarquia de reuso FLEXT](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/plans/2026-12-24-reuse-hierarchy/prd.md),
  dono da hierarquia, do mapa de reuso e dos consumidores
- **ADRs donas:** [ADR-015 R1](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/015-consumer-consumption-law.md#r1--facade-only-import-grammar),
  [ADR-018](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/018-generator-declarations.md),
  [ADR-028 Decisões 10, 18 e 21](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md),
  [ADR-036](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/036-flext-consumes-no-ai-hub-configuration.md)

<!-- TOC START -->

- [Problema](#problema)
- [Objetivos](#objetivos)
- [Não objetivos](#nao-objetivos)
- [Usuários](#usuarios)
- [Requisitos](#requisitos)
- [Arquitetura](#arquitetura)
- [Migração e rollout](#migracao-e-rollout)
- [Critérios de aceite](#criterios-de-aceite)
- [Riscos](#riscos)
- [Questões em aberto para o operador](#questoes-em-aberto-para-o-operador)
- [Referências](#referencias)

<!-- TOC END -->

## Problema

O `flext-infra` é quem aplica a hierarquia: gera a raiz de cada pacote, elege a rota de
cada import e reescreve os consumidores. Hoje a regra está certa e a saída dela é pobre.

1. **A falha não diz o que fazer.** A eleição da rota
   ([`normalization.py:776-858`](../../src/flext_infra/_utilities/_import_law/normalization.py))
   tenta a raiz, a fachada da raiz que compõe a classe e o pacote público mais próximo.
   Quando nenhum serve, a mensagem é só `forbidden imports have no lazy package route`
   e a lista de locais ([`normalization.py:401`](../../src/flext_infra/_utilities/_import_law/normalization.py)).
   Quem lê não sabe qual pacote precisa publicar o nome, nem de que forma. A regra entrou
   com `d7f5598756` e `65c97e57d5` (`flext-qq72t`); um consumidor interno relatou o
   `make gen` parado por ela em 24/12 (não reproduzido nesta revisão).
2. **A leitura de workspace não tem rota na raiz.** `FlextInfraWorkspaceDetector` é um
   serviço do subpacote `workspace`
   ([`workspace/detector.py:17-20`](../../src/flext_infra/workspace/detector.py)). A
   própria fachada `FlextInfra` o alcança pelo objeto do módulo,
   `workspace.FlextInfraWorkspaceDetector.load_workspace_spec(...)`, em seis pontos
   ([`api.py:66`](../../src/flext_infra/api.py), 310, 502, 544, 568 e 576), forma que a
   ADR-028, Decisão 10, item 1, proíbe em todo tier, pacote próprio incluído. O mesmo
   arquivo importa o módulo privado `flext_infra.codemod._rename` ([`api.py:22`](../../src/flext_infra/api.py)).
3. **O pacote é grande e pesado de abrir.** São 258.879 linhas não vazias de Python em
   `src` na revisão `59d3b6e4d5`. O estudo de 24/12 mediu `from flext_infra import u` em
   5 s e 1.982 módulos em processo frio; a página de adoção no Notion mediu 1.944 módulos
   para a fachada `s` em 23/12. O orçamento da ADR-028 é menos de 100.
4. **Leis sem regra registrada.** O catálogo ast-grep tinha 366 regras em 14/12; depois
   da retirada de 20/12, 348 desses identificadores não aparecem em `src` nem em
   `config`, e 160 eram proibições (estudo de 24/12). Nenhum registro diz quais o Ruff ou
   uma fase Rope já cobrem. A ADR-028, Decisão 21, proíbe perder uma regra.
5. **O pacote ainda nomeia um consumidor.** Na revisão `59d3b6e4d5`, o nome de um
   consumidor interno aparece em código e configuração, além das notas de versão: no
   texto gerado por [`_constants/docs.py:67`](../../src/flext_infra/_constants/docs.py) e
   `:87`, na lista `ci_infra_maintenance` de
   [`config/codegen.yaml:432`](../../src/flext_infra/config/codegen.yaml), no caminho
   `pressure_file` de `config/codegen.yaml:612` e em comentários. A hierarquia exige o
   contrário: o dono não conhece quem o consome.

## Objetivos

- Todo import de consumidor tem rota na raiz, ou a falha nomeia o dono e a forma que
  falta.
- O `flext-infra` cumpre na própria fachada a regra que aplica aos outros.
- Cada lei de forma tem um dono executável registrado (ferramenta e teste).

## Não objetivos

- Conhecer qualquer consumidor: o `flext-infra` decide pela fonte e pela MRO, nunca por
  nome de projeto ([ADR-036](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/036-flext-consumes-no-ai-hub-configuration.md)).
- Lista de exceções, rota escrita à mão ou mapa de compatibilidade (ADR-028 D21).
- Mudar as regras de supressão de `config/tooling.yaml`.
- Mover o Git para outro pacote antes da decisão do operador (questão 3).

## Usuários

| Usuário                         | Necessidade                                                                |
| ------------------------------- | -------------------------------------------------------------------------- |
| Autor de biblioteca `flext-*`   | Saber, pela falha, o que publicar na raiz                                  |
| Autor de consumidor             | Ter os imports reescritos pelo `make mod`, sem edição à mão                |
| Mantenedor do motor             | Saber qual lei cada fase sustenta antes de encolher o motor                |

## Requisitos

### Funcionais

| ID    | Prioridade | Requisito                                                                                                                                         | PRD pai     |
| ----- | ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------- | ----------- |
| I-01  | Must       | Quando a raiz publica o mesmo objeto, o codemod reescreve o import do consumidor para a raiz, também vindo de um subpacote público                | H-06        |
| I-02  | Must       | A falha de rota ausente nomeia, por local, o pacote dono, o nome e as formas possíveis de publicação (operação da fachada, classe na raiz, porta) | H-07        |
| I-03  | Must       | A eleição considera o ramo "pacote público mais próximo" só como diagnóstico para consumidor de fora do pacote dono; a rota de contrato é a raiz | H-01        |
| I-04  | Must       | A leitura da especificação de workspace e do contexto de resolução é publicada na raiz, como parte de `u.Infra` se for leitura pura de arquivos e Git, ou como operação da fachada `FlextInfra` | H-10 |
| I-05  | Must       | `api.py` do `flext-infra` não alcança classe por objeto de módulo nem importa módulo privado                                                      | H-01        |
| I-06  | Must       | Um registro diz, para cada um dos 348 identificadores ausentes, se a lei está coberta (ferramenta e teste), restaurada ou encerrada como migração única | -    |
| I-07  | Must       | O gerador escreve a declaração de singleton do `flext-core` e remove o `__getattr__` de módulo dos pacotes migrados                               | H-08        |
| I-08  | Should     | A fase `production-usage` vê classes aninhadas, não pula módulos gerados e não conta como uso um nome que só aparece com hífen numa string        | -           |

### Não funcionais

| ID    | Prioridade | Requisito                                                                                              |
| ----- | ---------- | ------------------------------------------------------------------------------------------------------ |
| IN-01 | Must       | Abrir cada letra e a fachada do `flext-infra` carrega menos de 100 módulos em processo novo            |
| IN-02 | Must       | A eleição de rota é calculada uma vez por execução (já vale: `cache(partial(...))` em `normalization.py`) |
| IN-03 | Must       | Nenhum texto, regra ou teste do pacote cita um consumidor pelo nome                                     |

## Arquitetura

```mermaid
flowchart LR
    src[fontes do workspace] --> gen[gerador: raiz lazy de cada pacote]
    src --> elect[eleição da rota publicada]
    gen --> elect
    elect -- raiz publica o objeto --> rewrite[codemod reescreve o import]
    elect -- fachada compõe --> report2[relatório: usar a fachada]
    elect -- sem rota --> report[falha com dono, nome e formas]
    rewrite --> gate[make gen e make check]
```

- A ordem de eleição continua a de `normalization.py`; o que muda é a saída: reescrita
  quando a raiz publica o mesmo objeto (I-01) e relatório útil nos outros casos (I-02).
  Reescrever um uso de classe para uma fachada muda a semântica e não é feito pelo
  codemod: vira item do relatório.
- A leitura de workspace (I-04) segue a forma (a) ou (b) do PRD pai. Se os métodos de
  classe do detector só leem arquivos e fatos do Git, eles pertencem a uma parte de
  `_utilities` composta em `u.Infra`; o serviço fica com o que tem estado.
- O registro de leis (I-06) é dado, não código: cada linha aponta a ferramenta mais
  barata que já verifica a lei (regra do Ruff, linha `banned-api`, Pyrefly, linha de
  `contracts.yaml`, parâmetro de fase existente), e só sem nenhuma delas entra Python novo.

## Migração e rollout

1. I-06 primeiro: o registro de leis antes de qualquer redução do motor, para não repetir
   a perda de 20/12.
2. I-02 e I-03 com fixtures de consumidor sintético (sem nome de projeto real).
3. I-04 e I-05 na mesma PR: a fachada própria passa a usar a rota que publica.
4. I-01 e I-07 quando o motor lazy do `flext-core` estiver na ponta.
5. Cada consumidor recebe as mudanças por `make upg`; o `make mod` dele aplica as
   reescritas.

## Critérios de aceite

| ID    | Requisito    | Condição observável                                                                                                   |
| ----- | ------------ | --------------------------------------------------------------------------------------------------------------------- |
| AC-01 | I-01         | Numa fixture, `from pkg.sub import X` vira `from pkg import X` no `make mod` quando a raiz publica `X`                  |
| AC-02 | I-02         | Numa fixture sem rota, a falha do `make gen` cita o pacote dono, o nome e as três formas                               |
| AC-03 | I-04, I-05   | `make check` do `flext-infra` passa, e `api.py` não contém `workspace.` nem `check.` como acesso a classe              |
| AC-04 | I-06         | O registro tem 348 linhas com destino, e cada lei coberta aponta um teste que falha sem ela                            |
| AC-05 | IN-01        | O portão de import em processo novo passa para as letras e a fachada do `flext-infra`                                  |
| AC-06 | IN-03        | A busca por nomes de consumidores em `src`, `config` e `docs/guides` do `flext-infra` não encontra nada; `config/tooling.yaml` só muda com autorização do operador e as notas de versão são histórico |

## Riscos

| Risco                                                                                        | Resposta                                                                        |
| -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Em clone limpo da revisão `8678dcf`, `make check` parou com `NameError: FlextInfraProtocolsRopeRuntime` (estudo de 24/12) | Reconferir na ponta antes da fase 1; a correção muda a regra de imports da frota |
| Encolher o motor antes do registro de leis perde proibições                                  | I-06 antes de qualquer remoção                                                  |
| Consumidores fixam revisões diferentes do `flext-infra`                                       | Correções chegam por `make upg`; o PRD pai ordena as fases                      |

## Questões em aberto para o operador

1. A leitura de workspace vai para `u.Infra` (leitura pura) ou para a fachada `FlextInfra`?
   Recomendação: `u.Infra`, se a revisão do detector confirmar que os métodos não têm
   estado.
2. O ramo "pacote público mais próximo" continua aceito como rota de consumidor de fora
   (texto atual da ADR-028, Decisão 10, item 1), ou só como diagnóstico (I-03)? A
   resposta muda a ADR-028; este PRD não a muda sozinho.
3. Git em runtime: mover para um pacote leve, ou esperar a medição das fachadas
   dinâmicas (`flext-sfy14`)?

## Referências

- Código na revisão `59d3b6e4d5`:
  [`_import_law/normalization.py`](../../src/flext_infra/_utilities/_import_law/normalization.py),
  [`api.py`](../../src/flext_infra/api.py),
  [`workspace/detector.py`](../../src/flext_infra/workspace/detector.py).
- Commits `d7f5598756` e `65c97e57d5` (`flext-qq72t`).
- Estudo "flext-infra: menos código, mais reuso" (24/12/2026), substituído por este PRD.
- PRD pai: requisitos H-01, H-06, H-07, H-08 e H-10.
