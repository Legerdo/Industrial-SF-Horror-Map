#include "BWLamp.h"

void FBWLampModel::Init(EBWLightMode InMode, EBWLampSource InSource, float Seed, bool bLit)
{
	Mode = InMode;
	Source = InSource;
	R.Initialize(FMath::RoundToInt(Seed * 7919.f) + 17);
	Time = R.FRandRange(0.f, 60.f);
	bStruck = false;
	Strikes = 0;
	Warm = bLit ? 1.f : 0.f;
	Raw = Out = bLit ? 1.f : 0.f;
	if (bLit) Go(EPhase::Hold, R.FRandRange(1.5f, 8.f), 1.f); else Go(EPhase::Off, 0, 0);
}

void FBWLampModel::Strike(int32 Count)
{
	Strikes = Count;
	Go(EPhase::Dark, R.FRandRange(.30f, .60f), Glow);
}

float FBWLampModel::Step(float Dt, bool bPowered)
{
	Time += Dt;
	Left -= Dt;
	if (!bPowered) { if (Phase != EPhase::Off) Go(EPhase::Off, 0, 0); Warm = FMath::Max(0.f, Warm - Dt / 40.f); }
	else if (Phase == EPhase::Off)
	{
		// power came back: tubes need a few strikes, the others simply come up
		if (Source == EBWLampSource::Tube) Strike(R.RandRange(1, 3)); else { Go(EPhase::Hold, R.FRandRange(4.f, 9.f), 1.f); bStruck = Source == EBWLampSource::Discharge; }
	}
	else if (Left <= 0)
	{
		switch (Phase)
		{
		case EPhase::Hold:
			if (Mode == EBWLightMode::Faulty) Strike(R.RandRange(2, 4));
			else if (Mode == EBWLightMode::Flicker) { Strikes = R.FRand() < .35f ? 1 : 0; Go(EPhase::Dip, R.FRandRange(.08f, .24f), R.FRandRange(.38f, .72f)); }
			else Left = 60;
			break;
		case EPhase::Dip:
			Go(EPhase::Hold, Strikes-- > 0 ? R.FRandRange(.30f, .55f) : R.FRandRange(4.f, 12.f), 1.f);
			break;
		case EPhase::Dark:   // dark long enough that no lamp flashes more than three times a second
			bStruck = true;
			if (--Strikes > 0) Go(EPhase::Flash, R.FRandRange(.05f, .11f), R.FRandRange(.40f, .85f));
			else if (Mode == EBWLightMode::Faulty && R.FRand() < .28f) { Go(EPhase::Flash, .06f, .35f); Strikes = -1; }
			else Go(EPhase::Hold, R.FRandRange(5.f, 14.f), 1.f);
			break;
		case EPhase::Flash:
			if (Strikes < 0) { Strike(R.RandRange(2, 3)); Left = R.FRandRange(1.2f, 3.2f); }   // the strike failed: a long dark pause
			else Go(EPhase::Dark, R.FRandRange(.30f, .60f), Glow);
			break;
		default: break;
		}
	}

	// how quickly light follows the arc or the filament
	float Rise = .014f, Fall = .040f;
	if (Source == EBWLampSource::Filament) { Rise = .060f; Fall = .110f; }
	else if (Source == EBWLampSource::Discharge) { Rise = .120f; Fall = .090f; }
	else if (Source == EBWLampSource::Led) { Rise = .008f; Fall = .020f; }
	Raw += (Target - Raw) * (1.f - FMath::Exp(-Dt / (Target > Raw ? Rise : Fall)));

	// cold lamps come up slowly: tubes from 70 % in a few seconds, discharge lamps from a faint glow in about ten
	if (bPowered && Phase == EPhase::Hold) Warm = FMath::Min(1.f, Warm + Dt / (Source == EBWLampSource::Discharge ? 10.f : 3.f));
	const float Cold = Source == EBWLampSource::Discharge ? .05f : Source == EBWLampSource::Tube ? .70f : 1.f;
	float K = Raw * FMath::Lerp(Cold, 1.f, FMath::SmoothStep(0.f, 1.f, Warm));
	if (Mode == EBWLightMode::Flicker) K *= 1.f - .035f * (.5f + .5f * FMath::PerlinNoise1D(Time * .9f));
	if (Mode == EBWLightMode::Pulse) K *= .30f + .70f * FMath::Square(.5f + .5f * FMath::Sin(Time * 2.6f));
	Out = !bPowered && K < .003f ? 0.f : bPowered ? FMath::Max(K, Glow) : K;
	return Out;
}

FLinearColor FBWLampModel::Tint() const
{
	switch (Source)
	{
	case EBWLampSource::Filament: return FMath::Lerp(FLinearColor(1.f, .50f, .20f), FLinearColor::White, FMath::SmoothStep(0.f, .95f, Raw));
	case EBWLampSource::Tube: return FMath::Lerp(FLinearColor(1.f, .74f, .60f), FLinearColor::White, FMath::SmoothStep(0.f, .45f, Raw));
	case EBWLampSource::Discharge: return FMath::Lerp(FLinearColor(1.f, .62f, .42f), FLinearColor::White, FMath::SmoothStep(.1f, 1.f, Warm));
	default: return FLinearColor::White;
	}
}
