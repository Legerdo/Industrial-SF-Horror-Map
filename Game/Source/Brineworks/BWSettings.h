#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameUserSettings.h"
#include "InputCoreTypes.h"
#include "BWSettings.generated.h"

/** One line of the control table. The input mapping, the on-screen key strip and the controls page are all built from it, so they cannot disagree. */
struct FBWControl
{
	FName Action;
	const TCHAR* Label;
	const TCHAR* Hint;
	TArray<FKey> Keys;
	TArray<FKey> Pad;
};

/** What the player can change. Saved in GameUserSettings.ini; test runs always use the defaults and never save. */
UCLASS(config = GameUserSettings, configdonotcheckdefaults)
class BRINEWORKS_API UBWSettings : public UGameUserSettings
{
	GENERATED_BODY()
public:
	UBWSettings();
	static UBWSettings* Get();
	static const TArray<FBWControl>& Controls();
	static FText KeyName(const FKey& Key);
	/** Set for scripted runs: nothing is written to the player's file. */
	static bool bNoSave;

	virtual void SetToDefaults() override;
	virtual void ApplyNonResolutionSettings() override;
	virtual void SaveSettings() override;

	/** 0 performance, 1 balanced, 2 quality (default), 3 cinematic. */
	void SetPreset(int32 Index);
	/** The preset the present values belong to, or -1 when something was changed by hand. */
	int32 CurrentPreset() const;
	void ClampValues();

	UPROPERTY(config) float RenderScale;
	/** 0 = Lumen surface cache, 1 = real materials at the ray hits of reflections, 2 = the same for bounce light too. */
	UPROPERTY(config) int32 HitLighting;
	UPROPERTY(config) bool bVolumetricFog;
	UPROPERTY(config) bool bMotionBlur;
	UPROPERTY(config) bool bFilmGrain;
	UPROPERTY(config) float Brightness;
	UPROPERTY(config) float FieldOfView;
	UPROPERTY(config) float Volume;
	UPROPERTY(config) bool bMuteInBackground;
	UPROPERTY(config) float MouseSpeed;
	UPROPERTY(config) float PadSpeed;
	UPROPERTY(config) bool bInvertY;
	UPROPERTY(config) bool bToggleRun;
	UPROPERTY(config) bool bHeadBob;
	UPROPERTY(config) bool bShowKeys;
	UPROPERTY(config) bool bShowObjective;
	UPROPERTY(config) bool bShowCrosshair;
	UPROPERTY(config) bool bShowFrameRate;
	UPROPERTY(config) int32 TextSize;

private:
	void OwnDefaults();
};
