$repoId = "fa1efad1-a9c7-4a50-bd99-c6fb0c044989"
$url = "http://localhost:8000/api/repos/$repoId/conversations"
$body = @{
    message = "What is this repository about?"
} | ConvertTo-Json

Write-Host "Creating conversation..."
$result = Invoke-RestMethod -Method Post -Uri $url -ContentType "application/json" -Body $body
$result | ConvertTo-Json -Depth 10
