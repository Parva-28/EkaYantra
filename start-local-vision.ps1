param(
    [ValidateSet('SmolVLM','Qwen')][string]$Model = 'SmolVLM',
    [ValidateSet(8340,8341)][int]$Port = 8340
)
$ErrorActionPreference = 'Stop'
$runtime = Join-Path $PSScriptRoot '.runtime/local-vision'
$name = if ($Model -eq 'Qwen') { 'Qwen3VL-2B-Instruct-Q4_K_M' } else { 'SmolVLM-500M-Instruct-Q8_0' }
$projector = if ($Model -eq 'Qwen') { 'mmproj-Qwen3VL-2B-Instruct-Q8_0' } else { "mmproj-$name" }
# Bound CPU vision-encoder work on large uploads while accepting the original PNG.
$visionArgs = if ($Model -eq 'Qwen') { '--image-max-tokens', '512' }
& "$runtime/bin/llama-server.exe" -m "$runtime/$name.gguf" --mmproj "$runtime/$projector.gguf" --host 127.0.0.1 --port $Port -a "local/$name" -c 4096 -np 1 -t 4 @visionArgs
exit $LASTEXITCODE
