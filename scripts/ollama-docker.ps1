# Ollama helper for the shared development container (T20, D30) — Windows.
# Usage: scripts/ollama-docker.ps1 {up|pull|status}
# The container is shared by the round's repositories: this script never stops
# it and never removes its volume.
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet('up', 'pull', 'status')]
    [string]$Action = 'up'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$Container = if ($env:CLINIC_OLLAMA_CONTAINER) { $env:CLINIC_OLLAMA_CONTAINER } else { 'ollama-agentes' }
$HostPort = if ($env:CLINIC_OLLAMA_PORT) { $env:CLINIC_OLLAMA_PORT } else { '11500' }
$Image = if ($env:CLINIC_OLLAMA_IMAGE) { $env:CLINIC_OLLAMA_IMAGE } else { 'ollama/ollama' }
$Volume = if ($env:CLINIC_OLLAMA_VOLUME) { $env:CLINIC_OLLAMA_VOLUME } else { 'ollama-agentes' }
$ChatModel = if ($env:CLINIC_CHAT_MODEL) { $env:CLINIC_CHAT_MODEL } else { 'qwen2.5:7b-instruct' }
$EmbeddingModel = if ($env:CLINIC_EMBEDDING_MODEL) { $env:CLINIC_EMBEDDING_MODEL } else { 'bge-m3' }
$Url = "http://127.0.0.1:$HostPort"

function Test-Container {
    $name = docker inspect -f '{{.Name}}' $Container 2>$null
    return $LASTEXITCODE -eq 0 -and $name
}

function Test-Running {
    $state = docker inspect -f '{{.State.Running}}' $Container 2>$null
    return $LASTEXITCODE -eq 0 -and $state -eq 'true'
}

function Start-Ollama {
    if (Test-Container) {
        if (-not (Test-Running)) {
            docker start $Container | Out-Null
        }
    }
    else {
        docker run -d --gpus all -p "${HostPort}:11434" -v "${Volume}:/root/.ollama" --name $Container $Image | Out-Null
    }
    for ($i = 0; $i -lt 60; $i++) {
        try {
            Invoke-RestMethod -Uri "$Url/api/version" -TimeoutSec 2 | Out-Null
            Write-Output "ollama ready at $Url"
            return
        }
        catch {
            Start-Sleep -Seconds 1
        }
    }
    throw "Ollama did not become ready at $Url"
}

function Get-Models {
    Invoke-RestMethod -Uri "$Url/api/tags" -TimeoutSec 3 | ConvertTo-Json -Depth 5
}

switch ($Action) {
    'up' { Start-Ollama }
    'pull' {
        Start-Ollama
        docker exec $Container ollama pull $EmbeddingModel
        docker exec $Container ollama pull $ChatModel
    }
    'status' {
        if (Test-Container) {
            $status = docker inspect -f '{{.State.Status}}' $Container
            Write-Output "container: $Container ($status)"
        }
        else {
            Write-Output "container: $Container (missing)"
        }
        Get-Models
    }
}
