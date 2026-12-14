# LLM Retry

LLM Retry adiciona retentativas aos modelos NVIDIA NIM cadastrados no VS Code como **OpenAI Compatible**, no modo **Chat Completions**. O proxy roda no Mac e usa o endpoint e a autenticação da configuração existente.

## Instalação

Requer macOS, VS Code 1.90 ou posterior e Python 3 em `/usr/bin/python3`.

1. Baixe o arquivo VSIX na página [Releases](../../releases).
2. No VS Code, execute **Extensions: Install from VSIX...** e selecione o arquivo.
3. Execute **Developer: Reload Window**.
4. Clique em **LLM Retry** na barra de status ou execute **LLM Retry: Controles NVIDIA**.

A extensão procura entradas personalizadas OpenAI Compatible com modo Chat Completions e origem HTTPS em `nvidia.com` ou seus subdomínios. Em seguida, encaminha essas entradas para o proxy local. Outros provedores continuam usando as rotas configuradas no editor.

## Controles

| Controle | Comportamento |
| --- | --- |
| **Play** | Ativa as tentativas extras para os modelos NVIDIA encaminhados. |
| **Pause** | Suspende a próxima tentativa até Play ou até expirar o prazo. |
| **Stop** | Encerra a sequência de tentativas extras. Novas solicitações ainda podem fazer a chamada inicial. |

A política permite até 15 tentativas em uma janela de cinco minutos para HTTP 429 ou sobrecarga identificada em HTTP 502/503. Os intervalos crescem com pequena variação e respeitam `Retry-After` quando enviado. O proxy atende uma chamada por vez. Depois que o provedor começa a devolver a resposta, o proxy repassa o fluxo. Use **Parar** no chat para cancelar a tarefa em execução.

## Configuração e restauração

Os arquivos ficam em `~/Library/Application Support/Code/User/`.

- `chatLanguageModels.json` recebe as URLs locais dos modelos migrados.
- `llm-retry-routes.json` associa as rotas locais aos endereços NVIDIA originais.
- `chatLanguageModels.json.before-llm-retry` guarda uma cópia do perfil anterior à primeira migração. Essa cópia pode conter configurações de autenticação e deve permanecer privada.

Para desinstalar, remova a extensão e restaure as URLs dos modelos migrados consultando o mapa de rotas. Para o Kimi que usava a versão antiga do proxy, o endpoint original é `https://integrate.api.nvidia.com/v1/chat/completions`. Recarregue a janela após restaurar as URLs. Se você fez outras edições no perfil desde a instalação, restaure apenas as URLs afetadas.

## Código

[`extension.js`](extension.js) registra os controles, inicia o processo local e atualiza as rotas. [`proxy.py`](proxy.py) encaminha as chamadas e aplica a política de retry. A [referência técnica](techinical_referrence.md) descreve o fluxo. As alterações ficam no [histórico de progresso](progress.md).
