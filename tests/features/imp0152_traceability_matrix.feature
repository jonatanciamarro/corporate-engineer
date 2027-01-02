# language: pt
Funcionalidade: Matriz de rastreabilidade SDD/BDD/TDD (IMP-0152)
  Como mantenedor do Corp-Pipeline
  Quero gerar uma matriz REQ <-> teste <-> cenario <-> codigo <-> PR
  Para provar cobertura comportamental e bloquear requisitos MEDIUM/HIGH sem evidencia

  Cenario: Requisito MEDIUM coberto por teste, cenario, codigo e PR
    Dado um workspace rastreavel com o requisito "REQ-IMP-9001-01" de risco MEDIUM
    Quando eu gero a matriz de rastreabilidade
    Entao o requisito "REQ-IMP-9001-01" fica coberto com testes, cenarios, codigo e PR
    E a matriz passa

  Cenario: Requisito MEDIUM sem teste nem cenario falha a matriz
    Dado um workspace com o requisito "REQ-IMP-9002-01" de risco MEDIUM sem evidencia
    Quando eu gero a matriz de rastreabilidade
    Entao a matriz reporta gap para o requisito "REQ-IMP-9002-01"
    E a matriz nao passa

  Cenario: Requisito LOW sem evidencia nao bloqueia
    Dado um workspace com o requisito "REQ-IMP-9003-01" de risco LOW sem evidencia
    Quando eu gero a matriz de rastreabilidade
    Entao a matriz passa
    E nenhum gap e reportado
