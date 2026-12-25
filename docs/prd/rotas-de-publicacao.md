# Rotas de publicação na raiz: requisitos do flext-infra

- **Status:** Draft
- **Owner:** operador FLEXT
- **Decision date:** pendente
- **Target phase:** 0.12.x (integração `0.12.0-dev`)
- **PRD pai:** [publicação na raiz e rotas de import](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/plans/2026-12-24-root-publication/plan.md),
  dono das formas de publicação (P-02) e dos consumidores
- **Documentos donos que este PRD não repete:**
  - [reuso hierárquico](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/plans/2026-12-24-hierarchical-reuse/plan.md):
    dono de cada capacidade, carregamento, hook de `settings` e `config`;
  - [flext-infra com menos código](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/plans/2026-12-24-infra-least-code/plan.md):
    destino das 366 leis do catálogo antigo, fase `production-usage`, código só de teste,
    fixtures grandes e dono de runtime do Git;
  - [geração e portões que impõem o reuso](hierarchy-enforcement.md): fachadas geradas,
    ligação do carregamento, portões de dono acima e de orçamento de import.
- **ADRs donas:** [ADR-015 R1](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/015-consumer-consumption-law.md#r1--facade-only-import-grammar),
  [ADR-028 Decisões 10 e 21](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md),
  [ADR-036](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/036-flext-consumes-no-ai-hub-configuration.md)

<!-- TOC START -->

- [Problema](#problema)
- [Objetivos](#objetivos)
- [Não objetivos](#nao-objetivos)
- [Usuários](#usuarios)
- [Requisitos](#requisitos)
  - [Funcionais](#funcionais)
  - [Não funcionais](#nao-funcionais)
- [Arquitetura](#arquitetura)
- [Migração e rollout](#migracao-e-rollout)
- [Critérios de aceite](#criterios-de-aceite)
- [Riscos](#riscos)
- [Questões em aberto para o operador](#questoes-em-aberto-para-o-operador)
- [Referências](#referencias)

<!-- TOC END -->

## Problema

O `flext-infra` é quem aplica a hierarquia: gera a raiz de cada pacote, elege a rota de
cada import e reescreve os consumidores. A regra de eleição está certa; a saída dela e a
própria fachada do pacote não estão.

1. **A falha não diz o que fazer.** A eleição da rota
   ([`normalization.py:776-858`](../../src/flext_infra/_utilities/_import_law/normalization.py))
   tenta a raiz, a fachada da raiz que compõe a classe e o pacote público mais próximo.
   Quando nenhum serve, a mensagem é só `forbidden imports have no lazy package route` e
   a lista de locais ([`normalization.py:401`](../../src/flext_infra/_utilities/_import_law/normalization.py)).
   Quem lê não sabe qual pacote precisa publicar o nome, nem de que forma. A regra entrou
   com `d7f5598756` e `65c97e57d5` (`flext-qq72t`); um consumidor interno relatou o
   `make gen` parado por ela em 24/12 (não reproduzido nesta revisão).
2. **A leitura de workspace não tem rota na raiz.** `FlextInfraWorkspaceDetector` é um
   serviço do subpacote `workspace`
   ([`workspace/detector.py:17-20`](../../src/flext_infra/workspace/detector.py)). A
   própria fachada `FlextInfra` o alcança pelo objeto do módulo,
   `workspace.FlextInfraWorkspaceDetector.load_workspace_spec(...)`, em seis pontos
   ([`api.py:66`](../../src/flext_infra/api.py), 310, 502, 544, 568 e 576), e chega a
   `check.FlextInfraWorkspaceChecker` do mesmo jeito em três (119, 131 e 145). A ADR-028,
   Decisão 10, item 1, proíbe essa forma em todo tier, pacote próprio incluído. O mesmo
   arquivo importa o módulo privado `flext_infra.codemod._rename`
   ([`api.py:22`](../../src/flext_infra/api.py)).
3. **O pacote ainda nomeia um consumidor.** Na revisão `59d3b6e4d5`, o nome de um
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
- O pacote decide pela fonte e pela MRO, nunca por nome de consumidor.

## Não objetivos

- Leis do catálogo antigo, fase `production-usage`, código só de teste e Git em runtime:
  são do PRD "flext-infra com menos código".
- Fachadas geradas, ligação do carregamento e orçamento de import: são do PRD irmão
  [geração e portões](hierarchy-enforcement.md).
- Lista de exceções, rota escrita à mão ou mapa de compatibilidade (ADR-028 D21).
- Mudar as regras de supressão de `config/tooling.yaml`.

## Usuários

| Usuário                       | Necessidade                                                 |
| ----------------------------- | ----------------------------------------------------------- |
| Autor de biblioteca `flext-*` | Saber, pela falha, o que publicar na raiz                   |
| Autor de consumidor           | Ter os imports reescritos pelo `make mod`, sem edição à mão |
| Mantenedor do `flext-infra`   | Uma fachada própria que passa na regra que ele aplica       |

## Requisitos

### Funcionais

| ID   | Prioridade | Requisito                                                                                                                                                                                       | Origem       |
| ---- | ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| I-01 | Must       | Quando a raiz publica o mesmo objeto, o codemod reescreve o import do consumidor para a raiz, também vindo de um subpacote público                                                              | PRD pai P-03 |
| I-02 | Must       | A falha de rota ausente nomeia, por local, o pacote dono, o nome e as formas possíveis de publicação (operação da fachada, classe na raiz, porta)                                               | PRD pai P-04 |
| I-03 | Must       | A eleição trata o ramo "pacote público mais próximo" conforme a decisão do operador na questão 2 do PRD pai; até lá o comportamento atual fica                                                  | PRD pai P-01 |
| I-04 | Must       | A leitura da especificação de workspace e do contexto de resolução é publicada na raiz, como parte de `u.Infra` se for leitura pura de arquivos e Git, ou como operação da fachada `FlextInfra` | PRD pai P-07 |
| I-05 | Must       | `api.py` do `flext-infra` não alcança classe por objeto de módulo nem importa módulo privado                                                                                                    | PRD pai P-06 |

### Não funcionais

| ID    | Prioridade | Requisito                                                                                                 |
| ----- | ---------- | --------------------------------------------------------------------------------------------------------- |
| IN-01 | Must       | A eleição de rota é calculada uma vez por execução (já vale: `cache(partial(...))` em `normalization.py`) |
| IN-02 | Must       | Nenhum texto, regra ou teste do pacote cita um consumidor pelo nome (PRD pai P-09)                        |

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
- A leitura de workspace (I-04) segue a forma (a) ou (b) de P-02 do PRD pai. Se os
  métodos de classe do detector só leem arquivos e fatos do Git, eles pertencem a uma
  parte de `_utilities` composta em `u.Infra`; o serviço fica com o que tem estado.
- IN-02 tira o nome do consumidor do texto gerado e da configuração: o valor vira um
  campo de configuração do projeto que o usa, não uma constante do `flext-infra`.

## Migração e rollout

1. I-02 e I-03 com fixtures de consumidor sintético (sem nome de projeto real).
2. I-04 e I-05 na mesma PR: a fachada própria passa a usar a rota que publica.
3. IN-02 a qualquer momento, sem tocar em `config/tooling.yaml`.
4. I-01 depois da fatia 3 do PRD de reuso hierárquico (forma de carregamento na ponta).
5. Cada consumidor recebe as mudanças por `make upg`; o `make mod` dele aplica as
   reescritas.

## Critérios de aceite

| ID    | Requisito  | Condição observável                                                                                                                                                                  |
| ----- | ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| AC-01 | I-01       | Numa fixture, `from pkg.sub import X` vira `from pkg import X` no `make mod` quando a raiz publica `X`                                                                               |
| AC-02 | I-02       | Numa fixture sem rota, a falha do `make gen` cita o pacote dono, o nome e as três formas                                                                                             |
| AC-03 | I-04, I-05 | `make check` do `flext-infra` passa, e `api.py` não contém `workspace.` nem `check.` como acesso a classe                                                                            |
| AC-04 | IN-01      | Uma execução de `make gen` elege cada rota uma vez (contagem no relatório de fase)                                                                                                   |
| AC-05 | IN-02      | A busca por nomes de consumidores em `src`, `config` e `docs/guides` não encontra nada; `config/tooling.yaml` só muda com autorização do operador e as notas de versão são histórico |

## Riscos

| Risco                                                            | Resposta                                                         |
| ---------------------------------------------------------------- | ---------------------------------------------------------------- |
| Mudar a mensagem de falha quebra testes que leem o texto inteiro | Os testes passam a afirmar dono, nome e forma, não o texto       |
| Mover a leitura de workspace muda chamadas internas da fachada   | I-04 e I-05 entram juntos, com os testes de comportamento atuais |
| Consumidores fixam revisões diferentes do `flext-infra`          | Correções chegam por `make upg`; o PRD pai ordena as fases       |

## Questões em aberto para o operador

As questões 2 e 3 do PRD pai (ramo "pacote público mais próximo" e destino da leitura de
workspace) decidem I-03 e I-04. Recomendação para a leitura de workspace: `u.Infra`, se
a revisão do detector confirmar que os métodos não têm estado. Este PRD não tem questão
própria.

## Referências

- Código na revisão `59d3b6e4d5`:
  [`_import_law/normalization.py`](../../src/flext_infra/_utilities/_import_law/normalization.py),
  [`api.py`](../../src/flext_infra/api.py),
  [`workspace/detector.py`](../../src/flext_infra/workspace/detector.py).
- Commits `d7f5598756` e `65c97e57d5` (`flext-qq72t`).
- PRD pai: requisitos P-01, P-03, P-04, P-06, P-07 e P-09.
