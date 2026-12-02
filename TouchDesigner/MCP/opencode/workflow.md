== [OpenCode-x-Ollama] ==

check context size
ollama ps

[create_new_model_with_larger_context_size]
touch Modelfile
ollama create qwen-coder-20k -f Modelfile
>= 24k -> crashes
nano ~/.config/opencode/opencode.jsonc


[symlink]
ln -s /opt/OpenCode/resources/opencode-cli /home/embryonia/.local/bin/opencode

[paths]
/opt/OpenCode

echo "XDG_CONFIG_HOME=$XDG_CONFIG_HOME"
opencode debug paths

== [MCP_server] ==

[create]
opencode mcp add touchdesigner --url http://127.0.0.1:13316/mcp

[authenticate]
OpenCode desktop app > /mcps > touchdesigner > allow full control
opencode mcp auth

[test_server]
curl -i http://127.0.0.1:13316/mcp

[verify]
opencode mcp list

[disable code mode -> accelerate]
opencode.jsonc >> "codemode": false

[restart]
opencode service restart

[remove_auth]
opencode auth logout

[ERROR:namespace_unavailable]
cause (?): adding "codemode: false" AFTER running w/o
solution: /reload

2. [plugin]
only needed for Claude Desktop?

3. [skills]

git clone https://github.com/TouchDesigner/TDMCPSkills.git
mkdir -p ~/.config/opencode/skills
cp -r TDMCPSkills/skills/td-* ~/.config/opencode/skills/