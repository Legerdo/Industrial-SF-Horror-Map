#include "BWSettings.h"
#include "AudioDevice.h"
#include "Engine/Engine.h"
#include "HAL/IConsoleManager.h"
#include "Misc/App.h"

bool UBWSettings::bNoSave = false;

namespace
{
	struct FPreset { int32 Light, Shadow, Rest; float Scale; int32 Hit; };
	// The light groups never go below "high": one step lower the engine switches Lumen off, and the rooms are lit by nothing else.
	constexpr FPreset Presets[] = { { 2, 2, 1, 58, 0 }, { 2, 2, 2, 67, 1 }, { 3, 3, 3, 75, 1 }, { 4, 4, 4, 100, 1 } };

	void Override(const TCHAR* Name, float Value)
	{
		if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(Name)) V->Set(Value, ECVF_SetByGameOverride);
	}
	void Override(const TCHAR* Name, int32 Value)
	{
		if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(Name)) V->Set(Value, ECVF_SetByGameOverride);
	}
}

UBWSettings::UBWSettings() { OwnDefaults(); }

UBWSettings* UBWSettings::Get() { return GEngine ? Cast<UBWSettings>(GEngine->GetGameUserSettings()) : nullptr; }

const TArray<FBWControl>& UBWSettings::Controls()
{
	static const TArray<FBWControl> Table = {
		{ TEXT("Move"), TEXT("이동"), TEXT("앞뒤와 좌우로 걷는다"), { EKeys::W, EKeys::A, EKeys::S, EKeys::D }, { EKeys::Gamepad_Left2D } },
		{ TEXT("Look"), TEXT("시점"), TEXT("둘러본다"), { EKeys::Mouse2D }, { EKeys::Gamepad_Right2D } },
		{ TEXT("Run"), TEXT("달리기"), TEXT("누르는 동안 달린다. 설정에서 한 번 눌러 켜는 방식으로 바꿀 수 있다"), { EKeys::LeftShift }, { EKeys::Gamepad_LeftThumbstick } },
		{ TEXT("CrouchToggle"), TEXT("앉기"), TEXT("앉거나 일어선다. 앉으면 발소리가 작아진다"), { EKeys::LeftControl, EKeys::C }, { EKeys::Gamepad_FaceButton_Right } },
		{ TEXT("Use"), TEXT("상호작용"), TEXT("문, 밸브, 차단기, 문서를 사용한다"), { EKeys::E }, { EKeys::Gamepad_FaceButton_Bottom } },
		{ TEXT("LampToggle"), TEXT("손전등"), TEXT("손전등을 켜고 끈다"), { EKeys::F }, { EKeys::Gamepad_DPad_Up } },
		{ TEXT("View"), TEXT("1·3인칭"), TEXT("1인칭과 어깨 너머 시점을 바꾼다"), { EKeys::V }, { EKeys::Gamepad_RightThumbstick } },
		{ TEXT("KeyStrip"), TEXT("조작키 표시"), TEXT("화면 아래의 조작키 안내를 켜고 끈다"), { EKeys::H }, { EKeys::Gamepad_DPad_Down } },
		{ TEXT("Menu"), TEXT("메뉴"), TEXT("게임을 멈추고 메뉴를 연다"), { EKeys::Escape }, { EKeys::Gamepad_Special_Right } } };
	return Table;
}

FText UBWSettings::KeyName(const FKey& K)
{
	static const TMap<FKey, const TCHAR*> Names = {
		{ EKeys::Mouse2D, TEXT("마우스") }, { EKeys::LeftShift, TEXT("Shift") }, { EKeys::LeftControl, TEXT("Ctrl") }, { EKeys::Escape, TEXT("Esc") },
		{ EKeys::Gamepad_Left2D, TEXT("왼쪽 스틱") }, { EKeys::Gamepad_Right2D, TEXT("오른쪽 스틱") }, { EKeys::Gamepad_LeftThumbstick, TEXT("L3") }, { EKeys::Gamepad_RightThumbstick, TEXT("R3") },
		{ EKeys::Gamepad_FaceButton_Bottom, TEXT("A") }, { EKeys::Gamepad_FaceButton_Right, TEXT("B") }, { EKeys::Gamepad_DPad_Up, TEXT("십자 ↑") }, { EKeys::Gamepad_DPad_Down, TEXT("십자 ↓") }, { EKeys::Gamepad_Special_Right, TEXT("Menu") } };
	const TCHAR* const* N = Names.Find(K);
	return N ? FText::FromString(*N) : K.GetDisplayName(false);
}

void UBWSettings::OwnDefaults()
{
	RenderScale = 75;
	HitLighting = 1;
	bVolumetricFog = true;
	bMotionBlur = false;
	bFilmGrain = true;
	Brightness = 1;
	FieldOfView = 82;
	Volume = 1;
	bMuteInBackground = true;
	MouseSpeed = 1;
	PadSpeed = 1;
	bInvertY = false;
	bToggleRun = false;
	bHeadBob = true;
	bShowKeys = true;
	bShowObjective = true;
	bShowCrosshair = true;
	bShowFrameRate = false;
	TextSize = 1;
}

void UBWSettings::SetToDefaults()
{
	Super::SetToDefaults();
	OwnDefaults();
	SetVSyncEnabled(true);
	SetPreset(2);
}

void UBWSettings::SetPreset(int32 Index)
{
	const FPreset& P = Presets[FMath::Clamp(Index, 0, int32(UE_ARRAY_COUNT(Presets)) - 1)];
	SetGlobalIlluminationQuality(P.Light);
	SetReflectionQuality(P.Light);
	SetShadowQuality(P.Shadow);
	SetTextureQuality(P.Rest);
	SetVisualEffectQuality(P.Rest);
	SetPostProcessingQuality(P.Rest);
	SetAntiAliasingQuality(FMath::Max(2, P.Rest));
	SetShadingQuality(P.Rest);
	SetViewDistanceQuality(P.Rest);
	RenderScale = P.Scale;
	HitLighting = P.Hit;
}

int32 UBWSettings::CurrentPreset() const
{
	for (int32 i = 0; i < int32(UE_ARRAY_COUNT(Presets)); ++i)
	{
		const FPreset& P = Presets[i];
		if (GetGlobalIlluminationQuality() == P.Light && GetReflectionQuality() == P.Light && GetShadowQuality() == P.Shadow && GetTextureQuality() == P.Rest && GetVisualEffectQuality() == P.Rest
			&& GetPostProcessingQuality() == P.Rest && GetAntiAliasingQuality() == FMath::Max(2, P.Rest) && FMath::IsNearlyEqual(RenderScale, P.Scale, .5f) && HitLighting == P.Hit) return i;
	}
	return -1;
}

void UBWSettings::ClampValues()
{
	RenderScale = FMath::Clamp(RenderScale, 50.f, 100.f);
	HitLighting = FMath::Clamp(HitLighting, 0, 2);
	Brightness = FMath::Clamp(Brightness, .7f, 1.4f);
	FieldOfView = FMath::Clamp(FieldOfView, 70.f, 100.f);
	Volume = FMath::Clamp(Volume, 0.f, 1.f);
	MouseSpeed = FMath::Clamp(MouseSpeed, .2f, 3.f);
	PadSpeed = FMath::Clamp(PadSpeed, .2f, 3.f);
	TextSize = FMath::Clamp(TextSize, 0, 2);
	SetGlobalIlluminationQuality(FMath::Clamp(GetGlobalIlluminationQuality(), 2, 4));
	SetReflectionQuality(FMath::Clamp(GetReflectionQuality(), 2, 4));
	SetShadowQuality(FMath::Clamp(GetShadowQuality(), 2, 4));
}

void UBWSettings::ApplyNonResolutionSettings()
{
	ClampValues();
	SetResolutionScaleValueEx(RenderScale);
	Super::ApplyNonResolutionSettings();
	Override(TEXT("r.VSync"), IsVSyncEnabled() ? 1 : 0);
	static constexpr int32 Mode[] = { 0, 2, 1 };
	Override(TEXT("r.Lumen.HardwareRayTracing.LightingMode"), Mode[HitLighting]);
	Override(TEXT("r.VolumetricFog"), bVolumetricFog ? 1 : 0);
	if (GEngine)
	{
		GEngine->DisplayGamma = 2.2f * Brightness;
		if (FAudioDeviceHandle Audio = GEngine->GetMainAudioDevice()) Audio->SetTransientPrimaryVolume(Volume);
	}
	FApp::SetUnfocusedVolumeMultiplier(bMuteInBackground ? 0.f : 1.f);
}

void UBWSettings::SaveSettings()
{
	if (!bNoSave) Super::SaveSettings();
}
