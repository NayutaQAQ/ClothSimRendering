using UnrealBuildTool;

public class ClothLabEditorTarget : TargetRules
{
    public ClothLabEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V7;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8;
        ExtraModuleNames.Add("ClothLab");
    }
}
