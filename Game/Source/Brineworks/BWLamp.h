#pragma once
#include "CoreMinimal.h"
#include "Math/RandomStream.h"
#include "BWLamp.generated.h"

UENUM(BlueprintType) enum class EBWLightMode : uint8 { Steady, Flicker, Faulty, Pulse };
/** What makes the light: it decides how fast the output follows the supply and how the colour shifts when it is weak. */
UENUM(BlueprintType) enum class EBWLampSource : uint8 { Tube, Filament, Discharge, Led };

/** Light output of one lamp over time. No engine state, so the same code runs in the game and in the automation tests.
 *  Flicker: weak supply - steady output with rare brown-outs. Faulty: the arc drops out and has to be struck again. */
struct BRINEWORKS_API FBWLampModel
{
	/** Output that is left while a powered lamp is dark (glowing electrodes). Never zero, so the light stays registered in the renderer. */
	static constexpr float Glow = .012f;

	void Init(EBWLightMode InMode, EBWLampSource InSource, float Seed, bool bLit);
	/** Advances the lamp and returns its level: 0 = no power, 1 = authored brightness. */
	float Step(float Dt, bool bPowered);
	float Level() const { return Out; }
	/** Colour multiplier for the current level. */
	FLinearColor Tint() const;
	/** True once for every strike of the arc (for the sound). */
	bool ConsumeStrike() { const bool b = bStruck; bStruck = false; return b; }

private:
	enum class EPhase : uint8 { Off, Hold, Dip, Dark, Flash };
	void Go(EPhase P, float Seconds, float InTarget) { Phase = P; Left = Seconds; Target = InTarget; }
	void Strike(int32 Count);
	EBWLightMode Mode = EBWLightMode::Steady;
	EBWLampSource Source = EBWLampSource::Tube;
	EPhase Phase = EPhase::Off;
	FRandomStream R;
	float Out = 0, Raw = 0, Target = 0, Left = 0, Time = 0, Warm = 1;
	int32 Strikes = 0;
	bool bStruck = false;
};
