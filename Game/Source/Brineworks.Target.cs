using UnrealBuildTool;
public class BrineworksTarget : TargetRules
{
	public BrineworksTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game; DefaultBuildSettings = BuildSettingsVersion.Latest; IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Brineworks");
	}
}
