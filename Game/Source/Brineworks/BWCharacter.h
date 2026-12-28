#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "BWCharacter.generated.h"

class ABWInteractable;
class UCameraComponent;
class UInputAction;
class UInputMappingContext;
class UPointLightComponent;
class USpotLightComponent;
class USpringArmComponent;
class USoundBase;
struct FInputActionValue;

/** Explorer: first person by default, V switches to an over-the-shoulder camera. */
UCLASS()
class BRINEWORKS_API ABWCharacter : public ACharacter
{
	GENERATED_BODY()
public:
	ABWCharacter();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	virtual void SetupPlayerInputComponent(UInputComponent* Input) override;

	void SetThirdPerson(bool bOn, bool bInstant = false);
	/** Free distance behind the head and whether the body is being drawn (third person). */
	float CameraDistance() const { return ArmNow; }
	bool IsBodyDrawn() const { return bBodyDrawn; }
	/** Which sideways camera position to use, given how far the camera could back away from each one. Prefers the current one, then the first in order that has room, else the roomiest. */
	static int32 PickShoulder(TArrayView<const float> Reach, float Want, int32 Current);
	bool IsThirdPerson() const { return bThird; }
	void SetFlashlight(bool bOn);
	bool IsFlashlightOn() const { return bLamp; }
	void SetSprint(bool bOn);
	/** Takes over what the player changed in the settings. */
	void ApplySettings();
	const UInputMappingContext* InputMap() const { return Context; }
	bool TryUse();
	ABWInteractable* Focused() const { return Focus.Get(); }

	void OpenReader(const FText& Title, const FText& Body);
	void CloseReader();
	bool IsReading() const { return bReading; }
	FText ReaderTitle, ReaderBody;
	UCameraComponent* GetCamera() const { return Camera; }

protected:
	void Move(const FInputActionValue& V);
	void Look(const FInputActionValue& V);
	void FindFocus();
	void Footsteps(float Dt);
	void PlaceShoulderCamera(float Dt, float K);

	UPROPERTY(VisibleAnywhere, Category = "BW") TObjectPtr<USpringArmComponent> Boom;
	UPROPERTY(VisibleAnywhere, Category = "BW") TObjectPtr<UCameraComponent> Camera;
	UPROPERTY(VisibleAnywhere, Category = "BW") TObjectPtr<USpotLightComponent> Lamp;
	UPROPERTY(VisibleAnywhere, Category = "BW") TObjectPtr<USpotLightComponent> LampSpill;
	/** Weak light that only reaches the suit (lighting channel 1): keeps the back readable when every lamp is in front of the player. */
	UPROPERTY(VisibleAnywhere, Category = "BW") TObjectPtr<UPointLightComponent> SuitFill;
	UPROPERTY(VisibleAnywhere, Category = "BW") TObjectPtr<UPointLightComponent> SuitRim;
	UPROPERTY() TObjectPtr<UInputMappingContext> Context;
	UPROPERTY() TMap<FName, TObjectPtr<UInputAction>> Actions;
	UPROPERTY() TArray<TObjectPtr<USoundBase>> StepMetal;
	UPROPERTY() TArray<TObjectPtr<USoundBase>> StepGrate;
	UPROPERTY() TArray<TObjectPtr<USoundBase>> StepSolid;
	UPROPERTY() TObjectPtr<USoundBase> LampClick;
	TWeakObjectPtr<ABWInteractable> Focus;

	bool bThird = false, bLamp = true, bReading = false, bSprint = false;
	float ViewBlend = 0, StepDistance = 0, Bob = 0, EyeHeight = 165;
	float BaseFov = 82, BobScale = 1;
	float ArmNow = 0, SideNow = 52;
	int32 Side = 0;
	bool bBodyDrawn = false;
	FQuat LampAim = FQuat::Identity;
	FVector LastStep = FVector::ZeroVector;
};
