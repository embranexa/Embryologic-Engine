[install]
curl -fsSL https://claude.ai/install.sh | bash

[connect]
claude mcp add --transport http --scope local touchdesigner http://127.0.0.1:13316/mcp

claude mcp add --transport http --scope local touchdesigner -- cmd /c npx -y mcp-remote@0.16.6 http://127.0.0.1:13316/mcp --allow-http

claude mcp remove touchdesigner