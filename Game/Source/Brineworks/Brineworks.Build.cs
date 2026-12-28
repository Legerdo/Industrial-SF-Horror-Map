using UnrealBuildTool;
public class Brineworks : ModuleRules
{
	public Brineworks(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "Slate", "SlateCore", "Json", "RHI", "RenderCore", "PhysicsCore", "AudioMixer" });
	}
}
