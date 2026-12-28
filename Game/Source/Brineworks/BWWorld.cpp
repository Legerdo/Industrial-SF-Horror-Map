#include "BWWorld.h"
#include "BWCharacter.h"
#include "BWStory.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "HAL/IConsoleManager.h"
#include "UObject/ConstructorHelpers.h"

static bool Live(const AActor* A, FName On, FName Off)
{
	const UBWStory* S = UBWStory::Get(A);
	return !S || (S->Has(On) && (Off.IsNone() || !S->Has(Off)));
}

// ---------------------------------------------------------------- light
ABWLight::ABWLight()
{
	PrimaryActorTick.bCanEverTick = true;
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);
	Fixture = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Fixture"));
	Fixture->SetupAttachment(Root);
	Fixture->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Spot = CreateDefaultSubobject<USpotLightComponent>(TEXT("Spot"));
	Point = CreateDefaultSubobject<UPointLightComponent>(TEXT("Point"));
	Rect = CreateDefaultSubobject<URectLightComponent>(TEXT("Rect"));
	for (ULocalLightComponent* L : { (ULocalLightComponent*)Spot.Get(), (ULocalLightComponent*)Point.Get(), (ULocalLightComponent*)Rect.Get() })
	{
		L->SetupAttachment(Root);
		L->SetMobility(EComponentMobility::Movable);
		L->IntensityUnits = ELightUnits::Candelas;
	}
}

ULocalLightComponent* ABWLight::Active() const
{
	switch (Kind)
	{
	case EBWLightKind::Spot: return Spot;
	case EBWLightKind::Point: return Point;
	case EBWLightKind::Rect: return Rect;
	default: return nullptr;
	}
}

void ABWLight::OnConstruction(const FTransform& T)
{
	Super::OnConstruction(T);
	for (ULocalLightComponent* L : { (ULocalLightComponent*)Spot.Get(), (ULocalLightComponent*)Point.Get(), (ULocalLightComponent*)Rect.Get() })
	{
		const bool bUse = L == Active();
		L->SetVisibility(bUse);
		L->bAffectsWorld = bUse;
		if (!bUse) continue;
		L->SetRelativeLocationAndRotation(LightOffset, LightAim);
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetIntensity(Candela);
		L->SetLightColor(Color, false);
		L->SetAttenuationRadius(Range);
		L->SetCastShadows(bShadows);
		L->SetVolumetricScatteringIntensity(Scatter);
	}
	Spot->SetInnerConeAngle(ConeInner);
	Spot->SetOuterConeAngle(ConeOuter);
	Spot->SetSourceRadius(SourceRadius);
	Point->SetSourceRadius(SourceRadius);
	Rect->SetSourceWidth(RectSize.X);
	Rect->SetSourceHeight(RectSize.Y);
	Rect->SetBarnDoorAngle(88);
}

/** Holds every lamp that is not steady at one level: -1 = off. Used to measure image stability and light response. */
static TAutoConsoleVariable<float> CVarLampHold(TEXT("bw.LampHold"), -1.f, TEXT("Fixed level for flickering lamps, -1 = play their own behaviour."));

void ABWLight::BeginPlay()
{
	Super::BeginPlay();
	Seed = FMath::Frac(FMath::Abs(GetActorLocation().X * .0137f + GetActorLocation().Y * .0071f + GetActorLocation().Z * .0193f)) * 100.f;
	const bool bAlways = OnEvent.IsNone() && OffEvent.IsNone() && Mode == EBWLightMode::Steady && SpinRate == 0;
	const bool bPower = Live(this, OnEvent, OffEvent);
	Feed = bPower ? 1.f : Standby;
	Lamp.Init(Mode, Source, Seed, bPower || Standby > 0);
	Apply(Lamp.Level() * Feed);
	if (bAlways) SetActorTickEnabled(false);
}

bool ABWLight::IsLightRegistered() const
{
	const ULocalLightComponent* L = Active();
	return L && L->IsVisible() && L->Intensity > 0;
}

void ABWLight::Apply(float NewLevel)
{
	if (FMath::Abs(NewLevel - Level) < .002f && (NewLevel > 0) == (Level > 0)) return;
	Level = NewLevel;
	if (ULocalLightComponent* L = Active())
	{
		// A powered lamp never reaches zero: taking the light out of the scene would throw away the shadow history and
		// make it come back as noise. It is only removed when its power is gone.
		if (Level > 0) { L->SetIntensity(Candela * Level); L->SetLightColor(Color * Lamp.Tint(), false); }
		if (L->GetVisibleFlag() != (Level > 0)) L->SetVisibility(Level > 0);
	}
	// custom data 4 dims the lens; 0 keeps the authored brightness
	Fixture->SetCustomPrimitiveDataFloat(4, 1.f - Level);
	for (const AActor* A : Glow)
	{
		TInlineComponentArray<UStaticMeshComponent*> Parts;
		if (A) A->GetComponents(Parts);
		for (UStaticMeshComponent* P : Parts) P->SetCustomPrimitiveDataFloat(4, 1.f - Level * GlowLevel);
	}
}

void ABWLight::Tick(float Dt)
{
	Super::Tick(Dt);
	const double Now = GetWorld()->GetTimeSeconds();
	const bool bPower = Live(this, OnEvent, OffEvent);
	if (!bPower) OnSince = -1;
	else if (OnSince < 0) OnSince = Now;
	const bool bFed = bPower && (OnEvent.IsNone() || Now - OnSince >= OnDelay);
	if (Standby > 0) Feed = FMath::FInterpTo(Feed, bFed ? 1.f : Standby, Dt, 1.4f); else Feed = 1;
	const float K = Lamp.Step(Dt, bFed || Standby > 0) * Feed;
	const float Hold = CVarLampHold.GetValueOnGameThread();
	Apply(Hold >= 0 && bFed && Mode != EBWLightMode::Steady ? FMath::Max(Hold, FBWLampModel::Glow) : K);
	if (Lamp.ConsumeStrike() && StrikeSound && bFed) UGameplayStatics::PlaySoundAtLocation(this, StrikeSound, GetActorLocation(), .45f, FMath::FRandRange(.92f, 1.1f), 0, Attenuation);
	if (SpinRate != 0) if (ULocalLightComponent* L = Active()) L->SetRelativeRotation(FRotator(LightAim.Pitch, FMath::Fmod(float(Now) * SpinRate + Seed, 360.f), 0));
}

// ---------------------------------------------------------------- spinner
ABWSwap::ABWSwap()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = .1f;
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	SetRootComponent(Mesh);
	Mesh->SetMobility(EComponentMobility::Movable);
}

void ABWSwap::Tick(float Dt)
{
	Super::Tick(Dt);
	if (OnEvent.IsNone() || !Live(this, OnEvent, NAME_None)) return;
	if (Since < 0) Since = GetWorld()->GetTimeSeconds();
	if (GetWorld()->GetTimeSeconds() - Since < Delay) return;
	if (After) Mesh->SetStaticMesh(After);
	SetActorTickEnabled(false);
}

ABWSpinner::ABWSpinner()
{
	PrimaryActorTick.bCanEverTick = true;
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	SetRootComponent(Mesh);
	Mesh->SetMobility(EComponentMobility::Movable);
}

void ABWSpinner::Tick(float Dt)
{
	Super::Tick(Dt);
	const float Goal = Live(this, OnEvent, NAME_None) ? FullRate : IdleRate;
	Rate = FMath::FInterpConstantTo(Rate, Goal, Dt, FMath::Max(1.f, FMath::Abs(FullRate - IdleRate)) / FMath::Max(.1f, SpinUpSeconds));
	if (Rate != 0) AddActorLocalRotation(FRotator(0, Rate * Dt, 0));
}

// ---------------------------------------------------------------- particles
ABWParticles::ABWParticles()
{
	PrimaryActorTick.bCanEverTick = true;
	Cards = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Cards"));
	SetRootComponent(Cards);
	Cards->SetMobility(EComponentMobility::Movable);
	Cards->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Cards->SetCastShadow(false);
	Cards->SetNumCustomDataFloats(3);
	Cards->bAffectDynamicIndirectLighting = false;
	Cards->bVisibleInRayTracing = false;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
	if (Plane.Succeeded()) Cards->SetStaticMesh(Plane.Object);
	Blocker = CreateDefaultSubobject<UBoxComponent>(TEXT("Blocker"));
	Blocker->SetupAttachment(Cards);
	Blocker->SetCollisionProfileName(TEXT("InvisibleWallDynamic"));
	Blocker->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void ABWParticles::BeginPlay()
{
	Super::BeginPlay();
	if (Material) Cards->SetMaterial(0, Material);
	if (!BlockerExtent.IsNearlyZero())
	{
		Blocker->SetUsingAbsoluteRotation(true);   // extents are in level axes, not along the jet
		Blocker->SetRelativeRotation(FQuat::Identity);
		Blocker->UpdateComponentToWorld();         // the flag alone does not refresh a jet that was placed rotated
		Blocker->SetBoxExtent(BlockerExtent);
		Blocker->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	}
	Parts.SetNum(FMath::Clamp(Count, 1, 400));
	for (int32 i = 0; i < Parts.Num(); ++i)
	{
		Spawn(Parts[i], 0);
		Parts[i].Age = Parts[i].Life * i / Parts.Num();
		if (Kind != EBWParticleKind::Dust) Parts[i].P += Parts[i].V * Parts[i].Age * .6f;
		Cards->AddInstance(FTransform::Identity, true);
	}
	bEmit = Live(this, OnEvent, OffEvent);
	Fade = bEmit ? 1.f : 0.f;
	if (BurstEvery > 0) { BurstTimer = FMath::FRandRange(.2f, BurstEvery); for (FP& P : Parts) P.bAlive = false; }
}

void ABWParticles::Spawn(FP& P, float Age)
{
	const FTransform T = GetActorTransform();
	const FVector J(FMath::FRandRange(-1.f, 1.f), FMath::FRandRange(-1.f, 1.f), FMath::FRandRange(-1.f, 1.f));
	P.P = T.TransformPosition(J * Extent);
	P.V = FMath::VRandCone(T.GetUnitAxis(EAxis::X), FMath::DegreesToRadians(Spread)) * Speed * FMath::FRandRange(.7f, 1.2f);
	P.Life = Life * FMath::FRandRange(.75f, 1.25f);
	P.Age = Age;
	P.Seed = FMath::FRand();
	P.bAlive = true;
}

void ABWParticles::Tick(float Dt)
{
	Super::Tick(Dt);
	Dt = FMath::Min(Dt, .05f);
	// the blocker follows the facility state no matter where the viewer is
	bEmit = Live(this, OnEvent, OffEvent);
	if (!bEmit && Blocker->GetCollisionEnabled() != ECollisionEnabled::NoCollision) Blocker->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC || !PC->PlayerCameraManager) return;
	const FVector Eye = PC->PlayerCameraManager->GetCameraLocation();
	if (FVector::DistSquared(Eye, GetActorLocation()) > FMath::Square(5200.f + Extent.GetMax())) return;

	Fade = FMath::FInterpConstantTo(Fade, bEmit ? 1.f : 0.f, Dt, Kind == EBWParticleKind::Dust ? .5f : 1.2f);
	bool bMay = bEmit;
	int32 Burst = MAX_int32;
	if (BurstEvery > 0)
	{
		BurstTimer -= Dt;
		if (BurstTimer <= 0 && bEmit) { BurstTimer = BurstEvery * FMath::FRandRange(.3f, 1.7f); Burst = FMath::RandRange(Parts.Num() / 4, Parts.Num()); }
		else bMay = false;
	}

	const float Time = GetWorld()->GetTimeSeconds();
	TArray<FTransform> X;
	X.SetNumUninitialized(Parts.Num());
	for (int32 i = 0; i < Parts.Num(); ++i)
	{
		FP& P = Parts[i];
		P.Age += Dt;
		if (P.Age >= P.Life) { P.bAlive = false; if (bMay && (Kind != EBWParticleKind::Dust || Fade > 0) && Burst-- > 0) Spawn(P, 0); }
		else if (!P.bAlive && bMay && Burst-- > 0) Spawn(P, 0);
		if (!P.bAlive) { X[i] = FTransform(FQuat::Identity, P.P, FVector::ZeroVector); continue; }
		const float K = P.Age / P.Life;
		float Size = 1, Alpha = 1, Stretch = 1;
		FVector Along = FVector::ZeroVector;
		switch (Kind)
		{
		case EBWParticleKind::Steam:
			P.V *= FMath::Exp(-1.7f * Dt);
			P.V.Z += Rise * Dt;
			P.V += FVector(FMath::PerlinNoise1D(Time * .7f + P.Seed * 40), FMath::PerlinNoise1D(Time * .6f + P.Seed * 70), 0) * 30 * Dt;
			Size = FMath::Lerp(SizeStart, SizeEnd, FMath::Pow(K, .62f));
			Alpha = FMath::SmoothStep(0.f, FMath::Lerp(.10f, .008f, Jet), K) * FMath::Pow(1 - K, 1.35f) * Opacity * (1 + Jet * 1.8f * FMath::Exp(-K * 11));   // a jet is densest at its opening, vapour fades in
			if (Jet > 0) { Along = P.V.GetSafeNormal(); Stretch = 1 + Jet * 3.4f * FMath::Exp(-K * 9); }
			break;
		case EBWParticleKind::Sparks:
			P.V.Z -= 980 * Dt;
			P.V *= FMath::Exp(-.6f * Dt);
			Size = FMath::Lerp(SizeStart, SizeStart * .4f, K);
			Alpha = FMath::Square(1 - K) * Opacity;
			Along = P.V.GetSafeNormal();
			Stretch = 1 + P.V.Size() * .012f;
			break;
		case EBWParticleKind::Drip:
			P.V.Z -= 980 * Dt;
			Size = SizeStart;
			Alpha = Opacity;
			Along = FVector::DownVector;
			Stretch = 1 + P.V.Size() * .006f;
			break;
		case EBWParticleKind::Dust:
			P.V = FVector(FMath::PerlinNoise1D(Time * .13f + P.Seed * 90), FMath::PerlinNoise1D(Time * .11f + P.Seed * 50), FMath::PerlinNoise1D(Time * .09f + P.Seed * 20) * .6f - .12f) * Speed;
			Size = FMath::Lerp(SizeStart, SizeEnd, P.Seed);
			Alpha = FMath::SmoothStep(0.f, .2f, K) * FMath::SmoothStep(0.f, .2f, 1 - K) * Opacity;
			break;
		}
		P.P += P.V * Dt;
		// the plane's normal (+Z) faces the camera; +X follows the motion for streaks
		const FVector N = (Eye - P.P).GetSafeNormal();
		const FQuat Q = Along.IsNearlyZero() ? FRotationMatrix::MakeFromZX(N, FVector::UpVector.RotateAngleAxis(P.Seed * 360 + (Kind == EBWParticleKind::Steam ? P.Age * 14 * (P.Seed - .5f) : 0), N)).ToQuat() : FRotationMatrix::MakeFromXZ(Along, N).ToQuat();
		X[i] = FTransform(Q, P.P, FVector(Size * Stretch, Size, Size) * .01f);
		Cards->SetCustomDataValue(i, 0, Alpha * Fade, false);
		Cards->SetCustomDataValue(i, 1, P.Seed, false);
		Cards->SetCustomDataValue(i, 2, K, false);
	}
	Cards->BatchUpdateInstancesTransforms(0, X, true, true, true);
}

// ---------------------------------------------------------------- sound
ABWSound::ABWSound()
{
	PrimaryActorTick.bCanEverTick = true;
	Audio = CreateDefaultSubobject<UAudioComponent>(TEXT("Audio"));
	SetRootComponent(Audio);
	Audio->bAutoActivate = false;
	Audio->bAllowSpatialization = true;
}

void ABWSound::BeginPlay()
{
	Super::BeginPlay();
	bWas = Live(this, OnEvent, OffEvent);
	Gain = bWas ? 1.f : 0.f;
	Next = FMath::FRandRange(Interval.X * .3f, FMath::Max(Interval.X, Interval.Y * .6f));
	if (Interval.X <= 0 && bWas) { Audio->SetVolumeMultiplier(Volume); Audio->Play(FMath::FRandRange(0.f, 3.f)); }
}

void ABWSound::Tick(float Dt)
{
	Super::Tick(Dt);
	const bool bOn = Live(this, OnEvent, OffEvent);
	if (Interval.X > 0)
	{
		if (!bOn) return;
		Next -= Dt;
		if (Next <= 0) { Next = FMath::FRandRange(Interval.X, Interval.Y); Audio->SetVolumeMultiplier(Volume * FMath::FRandRange(.6f, 1.f)); Audio->SetPitchMultiplier(FMath::FRandRange(.86f, 1.1f)); Audio->Play(); }
		return;
	}
	const float Goal = bOn ? 1.f : 0.f;
	if (Gain == Goal) return;
	if (bOn && !Audio->IsPlaying()) Audio->Play();
	Gain = FMath::FInterpConstantTo(Gain, Goal, Dt, 1.f / FMath::Max(.05f, FadeSeconds));
	Audio->SetVolumeMultiplier(FMath::Max(Gain * Volume, .0001f));
	if (Gain <= 0) Audio->Stop();
}

// ---------------------------------------------------------------- trigger
ABWTrigger::ABWTrigger()
{
	Box = CreateDefaultSubobject<UBoxComponent>(TEXT("Box"));
	SetRootComponent(Box);
	Box->SetCollisionProfileName(TEXT("Trigger"));
	Box->SetBoxExtent(FVector(100));
}

void ABWTrigger::NotifyActorBeginOverlap(AActor* Other)
{
	Super::NotifyActorBeginOverlap(Other);
	UBWStory* S = UBWStory::Get(this);
	if (!S || !Cast<ABWCharacter>(Other) || !S->HasAll(Requires) || (!Event.IsNone() && S->Has(Event))) return;
	S->Fire(Event);
	if (!Text.IsEmpty()) S->Say(Text, 6.f);
	if (Sound) UGameplayStatics::PlaySoundAtLocation(this, Sound, GetActorLocation());
	if (Event.IsNone()) Destroy();
}
