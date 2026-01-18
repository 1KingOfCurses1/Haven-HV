$convId = "2f684985-668f-4db1-9dac-440d3a321e3e"
$url = "http://localhost:8000/api/conversations/$convId/messages"
$body = @{
    role = "user"
    content = "Tell me about the README file"
} | ConvertTo-Json

Write-Host "Sending message to AI..."
$result = Invoke-RestMethod -Method Post -Uri $url -ContentType "application/json" -Body $body
$result | ConvertTo-Json -Depth 10
