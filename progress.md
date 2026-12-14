# Progresso

- 2026-12-14 · Extensão do VS Code para controlar retries do Kimi em uma rota local exclusiva.
- 2026-12-14 · extension.js, proxy.py e package.json · Adicionados controles Play, Pause e Stop, verificação do NIM e atualização exclusiva da URL do Kimi.
- 2026-12-14 · proxy.py e extension.js · Corrigida a sondagem sem credenciais. O NIM devolvia 400 para corpo vazio e devolve 401 para um pedido completo. A interface passou a informar o status HTTP ou erro de conexão.
- 2026-12-14 · Versão 1.0.2 usa a porta 18764 para evitar a reutilização do processo anterior, cujo encerramento foi bloqueado pelo ambiente.
- 2026-12-14 · extension.js, proxy.py e package.json · LLM Retry agora atende os modelos NVIDIA OpenAI Compatible, com migração da rota anterior do Kimi e identificação de cada endpoint pela URL original.
- 2026-12-14 · README.md · Documentadas a instalação por VSIX, a política de retry, os controles e a restauração das rotas.
- 2026-12-14 · README.md · Expanded the English documentation with observed NIM queue failures, request flow, retry timing, control behavior, compatibility, and rollback.
- 2026-12-14 · proxy.py e extension.js · Normalizado o alias de raciocínio exclusivamente no GLM 5.3 Flash após erros HTTP 400 de campo duplicado. A porta 18766 evita reutilizar o processo da versão anterior.
- 2026-12-14 · proxy.py e extension.js · Normalização aplicada a todos os modelos NVIDIA roteados, com migração das rotas locais de versões 1.1.0 e 1.1.1.
- 2026-12-14 · extension.js · Corrigido endereço do canal de controle: a versão 1.1.2 iniciava o proxy em 18767, mas consultava a porta anterior. Controle e rota de inferência agora usam a mesma URL base.
