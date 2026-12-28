#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BWInteract.generated.h"

class UStaticMeshComponent;
class UAudioComponent;
class USoundBase;
class USoundAttenuation;

/** Base for everything the player can use. Children implement the motion. */
UCLASS(Abstract)
class BRINEWORKS_API ABWInteractable : public AActor
{
	GENERATED_BODY()
public:
	ABWInteractable();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** Shown when usable, e.g. "문 열기". */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FText Prompt;
	/** Shown when a requirement is missing. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FText LockedText;
	/** Events that must have happened before use. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") TArray<FName> Requires;
	/** Event fired when the action completes. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FName Event;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") TObjectPtr<USoundBase> UseSound;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") TObjectPtr<USoundBase> LockedSound;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") TObjectPtr<USoundAttenuation> Attenuation;
	/** Point the prompt attaches to, relative to the actor. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FVector FocusOffset = FVector(0, 0, 110);

	virtual bool IsUsable() const { return !bDone; }
	bool IsLocked() const;
	FVector FocusPoint() const { return GetActorTransform().TransformPosition(FocusOffset); }
	/** Returns true when the action started. */
	bool Use(AActor* User);

protected:
	virtual void OnUsed(AActor* User) {}
	virtual void OnStoryEvent(FName Name) {}
	void Complete();
	void PlayAt(USoundBase* Sound) const;
	UPROPERTY(VisibleAnywhere, Category = "BW") TObjectPtr<USceneComponent> Root;
	bool bDone = false;
private:
	FDelegateHandle Handle;
};

UENUM(BlueprintType)
enum class EBWDoorMotion : uint8 { SplitSlide, SingleSlide, Swing };

/** Sliding split door, sliding gate or swinging hatch. */
UCLASS()
class BRINEWORKS_API ABWDoor : public ABWInteractable
{
	GENERATED_BODY()
public:
	ABWDoor();
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	virtual bool IsUsable() const override { return !bOpen; }

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") EBWDoorMotion Motion = EBWDoorMotion::SplitSlide;
	/** Slide distance in cm, or swing angle in degrees. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Travel = 72;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Seconds = 1.6f;
	/** Opens on its own when this event fires. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FName OpenOn;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") bool bStartOpen = false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "BW") TObjectPtr<UStaticMeshComponent> LeafA;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "BW") TObjectPtr<UStaticMeshComponent> LeafB;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "BW") TObjectPtr<UStaticMeshComponent> Status;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "BW") TObjectPtr<UStaticMeshComponent> StatusBack;
	bool IsOpen() const { return bOpen && Alpha >= 1.f; }

protected:
	virtual void OnUsed(AActor* User) override;
	virtual void OnStoryEvent(FName Name) override;
	void Pose();
	void RefreshStatus();
	bool bOpen = false;
	float Alpha = 0;
	float SwingSign = 1;
	FTransform BaseA, BaseB;
};

/** Handwheel valve or breaker lever: turns a part, then fires its event. */
UCLASS()
class BRINEWORKS_API ABWLever : public ABWInteractable
{
	GENERATED_BODY()
public:
	ABWLever();
	virtual void Tick(float Dt) override;
	virtual bool IsUsable() const override { return !bDone && !bMoving; }
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "BW") TObjectPtr<UStaticMeshComponent> Handle_;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FRotator Turn = FRotator(0, 0, 540);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") float Seconds = 2.4f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FText DoneText;
protected:
	virtual void OnUsed(AActor* User) override;
	float Alpha = 0;
	bool bMoving = false;
	FQuat Base;
};

/** Readable log or control panel. */
UCLASS()
class BRINEWORKS_API ABWTerminal : public ABWInteractable
{
	GENERATED_BODY()
public:
	ABWTerminal() { Prompt = FText::FromString(TEXT("기록 읽기")); }
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW") FText Title;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BW", meta = (MultiLine = true)) FText Body;
	virtual bool IsUsable() const override { return true; }
protected:
	virtual void OnUsed(AActor* User) override;
};
