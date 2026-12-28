using UnrealBuildTool;
public class BrineworksEditorTarget : TargetRules
{
	public BrineworksEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor; DefaultBuildSettings = BuildSettingsVersion.Latest; IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Brineworks");
	}
}
