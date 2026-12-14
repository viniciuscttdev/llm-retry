# Referência técnica

A extensão LLM Retry inicia o proxy na porta de loopback 18767 e reúne Play, Pause e Stop na barra de status. Na abertura, lê as entradas chat-completions do perfil do VS Code. Para origens HTTPS em nvidia.com, preserva o endereço em llm-retry-routes.json e substitui a URL do modelo pela rota local. A migração reconhece as duas portas antigas do Kimi. O backup do perfil usa permissões restritas.

O proxy valida a origem e encaminha a autorização e o corpo por HTTPS, sem seguir redirecionamentos. A política permite uma chamada ativa e até 15 tentativas em cinco minutos para HTTP 429 e sobrecarga 502/503. A resposta de sucesso segue em streaming. Os controles são globais para os modelos atendidos. Stop impede novas tentativas extras.

Para os modelos NVIDIA encaminhados pela extensão, o proxy converte o alias de raciocínio em reasoning_content quando necessário e preserva o campo canônico já preenchido. A correção mantém a chamada de ferramenta e o restante da mensagem.

O canal de controle e o endereço de inferência derivam da mesma URL base no cliente da extensão.
