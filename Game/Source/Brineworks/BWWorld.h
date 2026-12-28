#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BWLamp.h"
#include "BWWorld.generated.h"

class UAudioComponent;
class UBoxComponent;
class UInstancedStaticMeshComponent;
class ULocalLightComponent;
class UMaterialInterface;
class UPointLightComponent;
class URectLightComponent;
class USoundAttenuation;
class USoundBase;
class USpotLightComponent;
class UStaticMesh;
class UStaticMeshComponent;

UENUM(BlueprintType) enum class EBWLightKind : uint8 { Spot, Point, Rect, None };

/** Lamp fixture: visible housing plus its real light source, driven by facility events. */
UCLASS()
class BRINEWORKS_API ABWLight : public AActor
{
	GENERATED_BODY()
public:
	ABWLight();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") EBWLightKind Kind = EBWLightKind::Spot;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") EBWLightMode Mode = EBWLightMode::Steady;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") EBWLampSource Source = EBWLampSource::Tube;
	/** Played at the lamp whenever its arc strikes. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") TObjectPtr<USoundBase> StrikeSound;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") TObjectPtr<USoundAttenuation> Attenuation;
	/** Candela for spot and point lights; for rect lights candela along the normal. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Candela = 60;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FLinearColor Color = FLinearColor::White;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Range = 900;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float ConeInner = 28;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float ConeOuter = 58;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float SourceRadius = 4;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FVector2D RectSize = FVector2D(120, 12);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Scatter = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") bool bShadows = true;
	/** Placed modules (ceiling troughs, light panels) whose emissive parts follow this lamp, and how bright they are at full output. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") TArray<TObjectPtr<AActor>> Glow;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float GlowLevel = 1;
	/** Light position and aim relative to the fixture. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FVector LightOffset = FVector(0, 0, -8);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FRotator LightAim = FRotator(-90, 0, 0);
	/** On from this event on (None = from the start). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FName OnEvent;
	/** Dark from this event on. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FName OffEvent;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float OnDelay = 0;
	/** Share of the full output while OnEvent has not happened yet (battery circuit): 0 = dark until then. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Standby = 0;
	/** Degrees per second about the up axis, for beacons. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float SpinRate = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "BW") TObjectPtr<UStaticMeshComponent> Fixture;
	float GetLevel() const { return Level; }
	/** True while the light source is part of the scene; must not change while the lamp only flickers. */
	bool IsLightRegistered() const;

private:
	ULocalLightComponent* Active() const;
	void Apply(float NewLevel);
	UPROPERTY(VisibleAnywhere, Category = "BW") TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere, Category = "BW") TObjectPtr<USpotLightComponent> Spot;
	UPROPERTY(VisibleAnywhere, Category = "BW") TObjectPtr<UPointLightComponent> Point;
	UPROPERTY(VisibleAnywhere, Category = "BW") TObjectPtr<URectLightComponent> Rect;
	FBWLampModel Lamp;
	float Level = -1, Seed = 0;
	double OnSince = -1;
	float Feed = 1;
};

/** A fitting that looks different after an event, e.g. a switchboard whose displays follow the mains. Shows Mesh first and After from then on. */
UCLASS()
class BRINEWORKS_API ABWSwap : public AActor
{
	GENERATED_BODY()
public:
	ABWSwap();
	virtual void Tick(float Dt) override;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "BW") TObjectPtr<UStaticMeshComponent> Mesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") TObjectPtr<UStaticMesh> After;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FName OnEvent;
	/** Seconds between the event and the change (relays, screens starting). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Delay = 0;
private:
	double Since = -1;
};

/** Rotating machine part (fan, rotor). */
UCLASS()
class BRINEWORKS_API ABWSpinner : public AActor
{
	GENERATED_BODY()
public:
	ABWSpinner();
	virtual void Tick(float Dt) override;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "BW") TObjectPtr<UStaticMeshComponent> Mesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float IdleRate = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float FullRate = 60;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float SpinUpSeconds = 9;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FName OnEvent;
	float GetRate() const { return Rate; }
private:
	float Rate = 0;
};

UENUM(BlueprintType) enum class EBWParticleKind : uint8 { Steam, Sparks, Drip, Dust };

/** Small CPU-driven instanced emitter: steam, sparks, drips and floating dust, all lit or emissive cards. */
UCLASS()
class BRINEWORKS_API ABWParticles : public AActor
{
	GENERATED_BODY()
public:
	ABWParticles();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") EBWParticleKind Kind = EBWParticleKind::Steam;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") int32 Count = 26;
	/** Initial speed along the actor's X axis, cm/s. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Speed = 220;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Spread = 14;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Life = 1.8f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float SizeStart = 10;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float SizeEnd = 95;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Opacity = .5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Rise = 35;
	/** 0 = drifting vapour, 1 = high pressure: dense and drawn out along its flight right at the opening. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Jet = 0;
	/** Half extent of the spawn volume (dust) or start jitter. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FVector Extent = FVector(3, 3, 3);
	/** Intermittent emission: average seconds between bursts, 0 = continuous. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float BurstEvery = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FName OnEvent;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FName OffEvent;
	/** Solid blocker removed when OffEvent fires (live steam jet). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FVector BlockerExtent = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") TObjectPtr<UMaterialInterface> Material;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "BW") TObjectPtr<UInstancedStaticMeshComponent> Cards;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "BW") TObjectPtr<UBoxComponent> Blocker;
	bool IsEmitting() const { return bEmit; }
private:
	struct FP { FVector P, V; float Age, Life, Seed; bool bAlive; };
	void Spawn(FP& P, float Age);
	TArray<FP> Parts;
	bool bEmit = true;
	float BurstTimer = 0, BurstLeft = 0, Fade = 1;
};

/** Looping positional sound tied to facility events. */
UCLASS()
class BRINEWORKS_API ABWSound : public AActor
{
	GENERATED_BODY()
public:
	ABWSound();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "BW") TObjectPtr<UAudioComponent> Audio;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Volume = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float FadeSeconds = 2;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FName OnEvent;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FName OffEvent;
	/** Plays at random intervals (seconds) instead of looping when X > 0. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FVector2D Interval = FVector2D::ZeroVector;
private:
	float Next = 0, Gain = 0;
	bool bWas = false;
};

/** Fires an event and a line of text when the player walks in. */
UCLASS()
class BRINEWORKS_API ABWTrigger : public AActor
{
	GENERATED_BODY()
public:
	ABWTrigger();
	virtual void NotifyActorBeginOverlap(AActor* Other) override;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "BW") TObjectPtr<UBoxComponent> Box;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FName Event;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") TArray<FName> Requires;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FText Text;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") TObjectPtr<USoundBase> Sound;
};
