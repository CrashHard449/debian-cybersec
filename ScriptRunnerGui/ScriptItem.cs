using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace ScriptRunnerGui;

public class ScriptItem
{
    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;

    [JsonPropertyName("script")]
    public string Script { get; set; } = string.Empty;

    [JsonPropertyName("description")]
    public string Description { get; set; } = string.Empty;

    [JsonPropertyName("args")]
    public List<string> Args { get; set; } = new();

    public override string ToString() => Name;
}
