# language: pt
Funcionalidade: Contrato de tamanho do state.md
  Como mantenedor do Corp-Pipeline
  Quero que o state.md pequeno não bloqueie e o acima do teto bloqueie
  Para manter o turnover barato e o estado vivo legível

  Cenário: state.md pequeno nao bloqueia
    Dado um workspace com state.md de 120 bytes
    Quando o enforcer roda a auditoria publica
    Então nenhum contrato "state-size" bloqueia

  Cenário: state.md acima do teto bloqueia
    Dado um workspace com state.md de 60000 bytes
    Quando o enforcer roda a auditoria publica
    Então o contrato "state-size" bloqueia
