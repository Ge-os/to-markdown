param(
    [int]$NumParallel = 4,
    [int]$MaxLoadedModels = 2,
    [int]$MaxQueue = 32,
    [string]$KeepAlive = "-1"
)

$env:OLLAMA_NUM_PARALLEL = "$NumParallel"
$env:OLLAMA_MAX_LOADED_MODELS = "$MaxLoadedModels"
$env:OLLAMA_MAX_QUEUE = "$MaxQueue"
$env:OLLAMA_KEEP_ALIVE = "$KeepAlive"

[Environment]::SetEnvironmentVariable("OLLAMA_NUM_PARALLEL", "$NumParallel", "User")
[Environment]::SetEnvironmentVariable("OLLAMA_MAX_LOADED_MODELS", "$MaxLoadedModels", "User")
[Environment]::SetEnvironmentVariable("OLLAMA_MAX_QUEUE", "$MaxQueue", "User")
[Environment]::SetEnvironmentVariable("OLLAMA_KEEP_ALIVE", "$KeepAlive", "User")

Write-Host "Configured Ollama parallel settings for current session and user profile."
Write-Host "Restart Ollama server or open a new terminal for all processes to pick up changes."
