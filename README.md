# hexium-discord

Avisa num canal do Discord quando autores escolhidos publicam mods de Valheim no [Hexium](https://valheim.hexium.gg/). Roda a cada 30 minutos no GitHub Actions.

## Configuração

1. No Discord, crie um webhook em *Editar canal → Integrações → Webhooks* e copie a URL.
2. Neste repositório, em *Settings → Secrets and variables → Actions*, crie o secret `DISCORD_WEBHOOK_URL` com essa URL. Nunca a escreva em um arquivo.
3. Edite o `autores.txt`: um autor por linha, como aparece no link do mod.
4. Em *Actions → Hexium para Discord → Run workflow*, marque a opção de teste e execute.

Ao entrar na lista, os mods que o autor já tem são só registrados; os avisos começam na próxima publicação.

O `estado.json` é criado automaticamente e guarda o que já foi visto. Não o apague.
