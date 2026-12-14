# LLM Retry for VS Code

LLM Retry helps a VS Code chat or agent recover when a model on **NVIDIA NIM** is temporarily overloaded. It adds bounded retries to NVIDIA models configured in VS Code as **OpenAI Compatible → Chat Completions**. For an eligible failure, the extension waits and resubmits the same model request before the error reaches the chat.

## Why it exists

The extension grew out of a recurring failure with Kimi K3.1 Pro on NVIDIA NIM. The VS Code UI displayed **502 Rate limit exceeded**, while the raw provider response was **HTTP 503 Overloaded**. Some responses included this specific reason:

```text
router policy class "default" queue max_wait_ms limit reached (current=15000, limit=15000)
```

The December 14, 2026 logs showed that the same model could complete a response in **69.6 seconds**, then return that queue error on the next request, which began about **two seconds after** the successful request ended. Four sequential requests later hit the same queue limit. Another request succeeded in **54.6 seconds** and returned a tool call. These observations show that the failing requests hit the upstream **15-second queue wait limit**, and that successful requests could take much longer to finish. They also show why another attempt can help when capacity becomes available.

The extension gives the request more opportunities to succeed during a short period of overload. The provider still controls queue admission, account limits, and capacity. A sustained outage or quota restriction can outlast the retry window. The traces explain the failure that motivated the extension. They are not a benchmark of recovery rates across NVIDIA models.

## How a request flows

1. **Discover configured routes.** On startup, the extension finds custom Chat Completions entries with an HTTPS endpoint on `nvidia.com` or one of its subdomains. It saves a map of their original endpoints and rewrites those entries to use its local proxy. The route map contains endpoint URLs. The VS Code profile retains its authentication configuration.
2. **Forward the request.** The proxy listens on `127.0.0.1:18767` and uses the stored route to send the original request body and its authorization header over HTTPS to NVIDIA. The proxy handles one active model request at a time across all migrated routes. Parallel agents using those routes share that local queue.
3. **Retry eligible failures.** HTTP **429** is eligible. HTTP **502** or **503** is also eligible when the response body identifies overload or an upstream provider rate limit. Other upstream HTTP errors are returned to the editor.
4. **Back off before resending.** The base delays are **5, 10, 20, then 30 seconds**, with small random variation. A valid `Retry-After` can extend the delay. The policy allows **up to 15 total attempts**, including the first request, within a **five-minute retry window** measured from arrival at the local proxy. Time spent waiting for the local queue counts toward that window. If the next delay would exceed the deadline, the proxy ends the retry sequence early.
5. **Stream a successful response.** The proxy forwards the response as it arrives. The retry policy ends once the provider returns a successful response. An interrupted stream is not restarted automatically. A successful response can continue streaming after the retry window.

## Play, Pause, and Stop

The **LLM Retry** status-bar button opens the controls. They apply to every NVIDIA route managed by the local proxy.

| Control | Effect |
| --- | --- |
| **Play** | Allows automatic retries and resumes a paused retry sequence if it still has time left. |
| **Pause** | Holds the next extra attempt while the retry window continues to run. An in-flight request can finish. |
| **Stop** | Cancels pending extra attempts. Later chat requests can still make an initial call. Use **Stop** in the VS Code chat to cancel the chat task itself. |

## Install on macOS

Requirements are **VS Code 1.90 or later**, **Python 3** at `/usr/bin/python3`, and an existing NVIDIA OpenAI Compatible model configuration in VS Code.

1. Download the VSIX from [GitHub Releases](../../releases).
2. Run **Extensions: Install from VSIX...** in VS Code and select the downloaded file.
3. Run **Developer: Reload Window**.
4. Open **LLM Retry** from the status bar or run **LLM Retry: Controles NVIDIA** in the Command Palette.

The published version reads the standard macOS VS Code user configuration. The native NVIDIA provider, other API protocols, and endpoints on custom domains fall outside this version's route discovery.

## Restore the original routes

The extension uses the following files under `~/Library/Application Support/Code/User/`.

| File | Purpose |
| --- | --- |
| `chatLanguageModels.json` | Stores the active model configuration, including local URLs for migrated models. |
| `llm-retry-routes.json` | Maps local route IDs to their original NVIDIA endpoints. |
| `chatLanguageModels.json.before-llm-retry` | Backs up the profile before the first migration. Keep this file private because the profile may contain authentication settings. |

Before removing the extension, copy the original NVIDIA URLs from the route map back into the affected entries in `chatLanguageModels.json`. This preserves unrelated changes made since installation. The original public NIM URL for Kimi installations migrated from the earlier proxy is `https://integrate.api.nvidia.com/v1/chat/completions`. Uninstall the extension and reload the window after restoring the URLs.

## Implementation

[`extension.js`](extension.js) manages startup, route migration, and VS Code controls. [`proxy.py`](proxy.py) handles forwarding, streaming, and retries. See the [technical reference](techinical_referrence.md) and [change log](progress.md) for more detail.
