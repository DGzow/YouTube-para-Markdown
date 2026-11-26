# agendar_cofre.ps1 — cria (ou recria) a tarefa do Windows que leva ao cofre do Obsidian
# toda transcrição nova, venha do app, da extensão ou de onde for.
#
# Rode uma vez, no PowerShell, na pasta do app:
#     powershell -ExecutionPolicy Bypass -File .\agendar_cofre.ps1
# Para remover:
#     powershell -ExecutionPolicy Bypass -File .\agendar_cofre.ps1 -Remover
#
# O que a tarefa faz, a cada 15 minutos e ao entrar no Windows:
#     .venv\Scripts\pythonw.exe cofre.py --apply --log cofre.log
# pythonw = Python sem janela. O cofre.py só grava o que ainda não está no cofre (ou
# o que entrou só pelo dicionário, quando a IA voltar), então rodar de 15 em 15
# minutos não custa nada quando não há vídeo novo.

param([switch]$Remover)

$nome  = "YouTube para Markdown - cofre do Obsidian"
$pasta = $PSScriptRoot

if ($Remover) {
    Unregister-ScheduledTask -TaskName $nome -Confirm:$false -ErrorAction SilentlyContinue
    Write-Output "Tarefa removida: $nome"
    return
}

$pythonw = Join-Path $pasta ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) { throw "Não achei $pythonw. Crie o ambiente .venv primeiro." }

$acao = New-ScheduledTaskAction -Execute $pythonw `
    -Argument 'cofre.py --apply --log cofre.log' -WorkingDirectory $pasta

# Dois gatilhos: ao entrar no Windows, e de 15 em 15 minutos a partir de agora.
$aoEntrar = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$aCada15  = New-ScheduledTaskTrigger -Once -At (Get-Date) `
    -RepetitionInterval (New-TimeSpan -Minutes 15)

# IgnoreNew: se a rodada anterior ainda estiver trabalhando (vários vídeos novos de uma
# vez), a próxima não começa em paralelo. Limite de 1 h para uma rodada travada não
# segurar a fila para sempre.
$ajustes = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1) -StartWhenAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

# Interactive: roda só com você logado. É quando a unidade H: (Google Drive) existe.
$quem = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive

Register-ScheduledTask -TaskName $nome -Action $acao -Trigger $aoEntrar, $aCada15 `
    -Settings $ajustes -Principal $quem -Force | Out-Null
Write-Output "Tarefa criada: $nome (a cada 15 min e ao entrar no Windows)"
