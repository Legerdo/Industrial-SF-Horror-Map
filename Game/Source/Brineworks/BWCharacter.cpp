#include "BWCharacter.h"
#include "BWGame.h"
#include "BWInteract.h"
#include "BWMenu.h"
#include "BWSettings.h"
#include "Animation/AnimInstance.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float WalkSpeed = 210, SprintSpeed = 400, CrouchSpeed = 120;
	constexpr float ShoulderArm = 165, ShoulderUp = 6, ShoulderWant = 112;
	constexpr float Shoulders[] = { 52, 38, 26, -38, -52, 16, -20 };   // sideways positions in order of preference; the narrow ones are for galleries and door frames
}

ABWCharacter::ABWCharacter()
{
	PrimaryActorTick.bCanEverTick = true;
	GetCapsuleComponent()->InitCapsuleSize(34, 90);
	bUseControllerRotationYaw = true;

	UCharacterMovementComponent* M = GetCharacterMovement();
	M->MaxWalkSpeed = WalkSpeed;
	M->MaxWalkSpeedCrouched = CrouchSpeed;
	M->MaxAcceleration = 1100;
	M->BrakingDecelerationWalking = 1300;
	M->MaxStepHeight = 32;
	M->SetWalkableFloorAngle(48);
	M->GetNavAgentPropertiesRef().bCanCrouch = true;
	M->SetCrouchedHalfHeight(62);
	M->JumpZVelocity = 0;

	Boom = CreateDefaultSubobject<USpringArmComponent>(TEXT("Boom"));
	Boom->SetupAttachment(GetCapsuleComponent());
	Boom->bUsePawnControlRotation = true;
	Boom->bDoCollisionTest = false;   // PlaceShoulderCamera keeps the camera out of walls
	Boom->TargetArmLength = 0;
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(Boom, USpringArmComponent::SocketName);
	Camera->SetFieldOfView(82);

	auto MakeLamp = [this](const TCHAR* Name, float Inner, float Outer, float Candela)
	{
		USpotLightComponent* L = CreateDefaultSubobject<USpotLightComponent>(Name);
		L->SetupAttachment(Camera);
		L->SetRelativeLocation(FVector(8, 24, 4));
		L->IntensityUnits = ELightUnits::Candelas;
		L->SetIntensity(Candela);
		L->SetInnerConeAngle(Inner);
		L->SetOuterConeAngle(Outer);
		L->SetAttenuationRadius(2600);
		L->SetSourceRadius(2.5f);
		L->SetUseTemperature(true);
		L->SetTemperature(5200);
		L->SetVolumetricScatteringIntensity(.35f);
		L->SetSpecularScale(.55f);   // a small bright source right beside the eye: at full strength every flat pane answers with a white burst
		return L;
	};
	Lamp = MakeLamp(TEXT("Lamp"), 7, 19, 180);
	LampSpill = MakeLamp(TEXT("LampSpill"), 12, 44, 12);
	LampSpill->SetCastShadows(false);

	auto MakeSuitLight = [this](const TCHAR* Name, float Candela, float Kelvin)
	{
		UPointLightComponent* L = CreateDefaultSubobject<UPointLightComponent>(Name);
		L->SetupAttachment(GetCapsuleComponent());
		L->IntensityUnits = ELightUnits::Candelas;
		L->SetIntensity(Candela);
		L->SetAttenuationRadius(420);
		L->SetSourceRadius(30);
		L->SetUseTemperature(true);
		L->SetTemperature(Kelvin);
		L->SetCastShadows(false);
		L->SetVolumetricScatteringIntensity(0);
		L->SetIndirectLightingIntensity(0);
		L->bAffectReflection = false;
		L->bAffectGlobalIllumination = false;
		L->bAllowMegaLights = false;          // two small unshadowed lights are cheaper and noise-free in the ordinary pass
		L->SetLightingChannels(false, true, false);
		L->SetVisibility(false);
		return L;
	};
	SuitFill = MakeSuitLight(TEXT("SuitFill"), 1.6f, 4300);
	SuitRim = MakeSuitLight(TEXT("SuitRim"), 2.4f, 6200);

	GetMesh()->SetRelativeLocationAndRotation(FVector(0, 0, -90), FRotator(0, -90, 0));
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> Body(TEXT("/Game/Char/SKM_Suit.SKM_Suit"));
	static ConstructorHelpers::FClassFinder<UAnimInstance> Anim(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed"));
	if (Body.Succeeded()) GetMesh()->SetSkeletalMeshAsset(Body.Object);
	if (Anim.Succeeded()) GetMesh()->SetAnimInstanceClass(Anim.Class);
	GetMesh()->SetOwnerNoSee(true);
	GetMesh()->bCastHiddenShadow = true;
	GetMesh()->SetLightingChannels(true, true, false);
}

void ABWCharacter::BeginPlay()
{
	Super::BeginPlay();
	auto Load = [](TArray<TObjectPtr<USoundBase>>& Out, const TCHAR* Kind)
	{
		for (int32 i = 1; i <= 5; ++i)
			if (USoundBase* S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Audio/S_Step_%s_%d.S_Step_%s_%d"), Kind, i, Kind, i), nullptr, LOAD_NoWarn | LOAD_Quiet)) Out.Add(S);
	};
	Load(StepMetal, TEXT("Metal"));
	Load(StepGrate, TEXT("Grate"));
	Load(StepSolid, TEXT("Solid"));
	LampClick = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/S_LampClick.S_LampClick"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	LastStep = GetActorLocation();
	LampAim = GetControlRotation().Quaternion();
	ApplySettings();
}

void ABWCharacter::SetupPlayerInputComponent(UInputComponent* Input)
{
	Super::SetupPlayerInputComponent(Input);
	Context = NewObject<UInputMappingContext>(this);
	for (const FBWControl& C : UBWSettings::Controls())
	{
		const bool bAxis = C.Action == TEXT("Move") || C.Action == TEXT("Look");
		UInputAction* A = NewObject<UInputAction>(this, C.Action);
		A->ValueType = bAxis ? EInputActionValueType::Axis2D : EInputActionValueType::Boolean;
		Actions.Add(C.Action, A);
		for (const FKey& K : C.Keys)
		{
			FEnhancedActionKeyMapping& Map = Context->MapKey(A, K);
			if (K == EKeys::W || K == EKeys::S) Map.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(Context));
			if (K == EKeys::S || K == EKeys::A) Map.Modifiers.Add(NewObject<UInputModifierNegate>(Context));
		}
		for (const FKey& K : C.Pad)
		{
			FEnhancedActionKeyMapping& Map = Context->MapKey(A, K);
			if (bAxis) Map.Modifiers.Add(NewObject<UInputModifierDeadZone>(Context));
			if (C.Action != TEXT("Look")) continue;
			// a stick gives a speed, a mouse gives a distance
			UInputModifierScalar* Rate = NewObject<UInputModifierScalar>(Context);
			Rate->Scalar = FVector(110, 75, 1);
			Map.Modifiers.Add(Rate);
			Map.Modifiers.Add(NewObject<UInputModifierScaleByDeltaTime>(Context));
		}
	}
	auto Act = [this](const TCHAR* Name) { return Actions.FindChecked(Name).Get(); };

	if (const APlayerController* PC = Cast<APlayerController>(GetController()))
		if (UEnhancedInputLocalPlayerSubsystem* S = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer())) S->AddMappingContext(Context, 0);

	UEnhancedInputComponent* E = CastChecked<UEnhancedInputComponent>(Input);
	E->BindAction(Act(TEXT("Move")), ETriggerEvent::Triggered, this, &ABWCharacter::Move);
	E->BindAction(Act(TEXT("Look")), ETriggerEvent::Triggered, this, &ABWCharacter::Look);
	E->BindActionValueLambda(Act(TEXT("Use")), ETriggerEvent::Started, [this](const FInputActionValue&) { TryUse(); });
	E->BindActionValueLambda(Act(TEXT("LampToggle")), ETriggerEvent::Started, [this](const FInputActionValue&) { SetFlashlight(!bLamp); });
	E->BindActionValueLambda(Act(TEXT("View")), ETriggerEvent::Started, [this](const FInputActionValue&) { SetThirdPerson(!bThird); });
	E->BindActionValueLambda(Act(TEXT("Run")), ETriggerEvent::Started, [this](const FInputActionValue&) { const UBWSettings* S = UBWSettings::Get(); SetSprint(S && S->bToggleRun ? !bSprint : true); });
	E->BindActionValueLambda(Act(TEXT("Run")), ETriggerEvent::Completed, [this](const FInputActionValue&) { const UBWSettings* S = UBWSettings::Get(); if (!S || !S->bToggleRun) SetSprint(false); });
	E->BindActionValueLambda(Act(TEXT("KeyStrip")), ETriggerEvent::Started, [](const FInputActionValue&) { if (UBWSettings* S = UBWSettings::Get()) { S->bShowKeys = !S->bShowKeys; S->SaveSettings(); } });
	E->BindActionValueLambda(Act(TEXT("Menu")), ETriggerEvent::Started, [this](const FInputActionValue&)
	{
		if (bReading) { CloseReader(); return; }
		const APlayerController* PC = Cast<APlayerController>(GetController());
		if (ABWHud* H = PC ? Cast<ABWHud>(PC->GetHUD()) : nullptr) H->OpenPause();
	});
	E->BindActionValueLambda(Act(TEXT("CrouchToggle")), ETriggerEvent::Started, [this](const FInputActionValue&) { IsCrouched() ? UnCrouch() : Crouch(); });
}

void ABWCharacter::Move(const FInputActionValue& V)
{
	if (bReading) return;
	const FVector2D A = V.Get<FVector2D>();
	const FRotator Yaw(0, GetControlRotation().Yaw, 0);
	AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::X), A.Y);
	AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::Y), A.X);
}

void ABWCharacter::Look(const FInputActionValue& V)
{
	if (bReading) return;
	const FVector2D A = V.Get<FVector2D>();
	const UBWSettings* S = UBWSettings::Get();
	const float K = .55f * (!S ? 1.f : FBWDevice::bPad ? S->PadSpeed : S->MouseSpeed);
	AddControllerYawInput(A.X * K);
	AddControllerPitchInput(-A.Y * K * (S && S->bInvertY ? -1 : 1));
}

void ABWCharacter::ApplySettings()
{
	const UBWSettings* S = UBWSettings::Get();
	if (!S) return;
	BaseFov = S->FieldOfView;
	BobScale = S->bHeadBob ? 1.f : 0.f;
	FPostProcessSettings& P = Camera->PostProcessSettings;
	P.bOverride_MotionBlurAmount = P.bOverride_MotionBlurMax = S->bMotionBlur;
	P.MotionBlurAmount = .4f;
	P.MotionBlurMax = 3;
	P.bOverride_FilmGrainIntensity = !S->bFilmGrain;
	P.FilmGrainIntensity = 0;
}

void ABWCharacter::SetSprint(bool bOn)
{
	bSprint = bOn;
	GetCharacterMovement()->MaxWalkSpeed = bOn ? SprintSpeed : WalkSpeed;
}

void ABWCharacter::SetThirdPerson(bool bOn, bool bInstant)
{
	bThird = bOn;
	if (bInstant) ViewBlend = bOn ? 1.f : 0.f;
}

void ABWCharacter::SetFlashlight(bool bOn)
{
	if (bLamp != bOn && LampClick) UGameplayStatics::PlaySoundAtLocation(this, LampClick, GetActorLocation(), .5f);
	bLamp = bOn;
	Lamp->SetVisibility(bOn);
	LampSpill->SetVisibility(bOn);
}

void ABWCharacter::OpenReader(const FText& Title, const FText& Body)
{
	ReaderTitle = Title;
	ReaderBody = Body;
	bReading = true;
}

void ABWCharacter::CloseReader() { bReading = false; }

bool ABWCharacter::TryUse()
{
	if (bReading) { CloseReader(); return true; }
	FindFocus();
	return Focus.IsValid() && Focus->Use(this);
}

/** The camera sits inside the head, so the body has to be left out when the ray tracing scene itself is being looked at. */
static TAutoConsoleVariable<int32> CVarBodyInRays(TEXT("bw.BodyInRays"), 1, TEXT("0 leaves the player's body out of ray tracing (diagnostic views)."));

void ABWCharacter::Tick(float Dt)
{
	Super::Tick(Dt);
	ViewBlend = FMath::FInterpConstantTo(ViewBlend, bThird ? 1.f : 0.f, Dt, 3.2f);
	const float K = FMath::SmoothStep(0.f, 1.f, ViewBlend);

	const float Speed = GetVelocity().Size2D();
	const bool bGround = GetCharacterMovement()->IsMovingOnGround();
	EyeHeight = FMath::FInterpTo(EyeHeight, IsCrouched() ? 104.f : 165.f, Dt, 9.f);
	Bob += Dt * (bGround ? Speed : 0) * .0205f;
	const float Amp = FMath::Clamp(Speed / WalkSpeed, 0.f, 1.4f) * (1 - K) * BobScale;
	const FVector Sway(0, FMath::Sin(Bob) * .55f * Amp, -FMath::Abs(FMath::Cos(Bob)) * 1.1f * Amp);
	const float Feet = -GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	Boom->SetRelativeLocation(FVector(0, 0, Feet + EyeHeight - 4 * K));
	PlaceShoulderCamera(Dt, K);
	Boom->TargetArmLength = ArmNow * K;
	Boom->SocketOffset = FVector(0, SideNow, ShoulderUp) * K + Sway + FVector(10 * (1 - K), 0, 0);
	Camera->SetFieldOfView(FMath::Lerp(BaseFov, 82.f, K) + 5 * K * (1 - FMath::SmoothStep(95.f, 140.f, ArmNow)));
	const bool bHide = ViewBlend < .35f || ArmNow * K < 48;
	bBodyDrawn = !bHide;
	GetMesh()->SetOwnerNoSee(bHide);
	GetMesh()->SetVisibleInRayTracing(CVarBodyInRays.GetValueOnGameThread() != 0);
	TArray<USceneComponent*> Gear;
	GetMesh()->GetChildrenComponents(true, Gear);
	for (USceneComponent* G : Gear) if (UPrimitiveComponent* P = Cast<UPrimitiveComponent>(G)) P->SetOwnerNoSee(bHide);

	// the lamp trails the head slightly, which keeps its shadows alive while looking around
	LampAim = FMath::QInterpTo(LampAim, GetControlRotation().Quaternion(), Dt, 11.f);
	const FVector Shoulder = Boom->GetComponentLocation() + GetControlRotation().RotateVector(FVector(16, 22, 2));
	Lamp->SetWorldLocationAndRotation(Shoulder, LampAim);
	LampSpill->SetWorldLocationAndRotation(Shoulder, LampAim);

	const FRotator Heading(0, GetControlRotation().Yaw, 0);
	const FVector Chest = GetActorLocation() + FVector(0, 0, Feet + EyeHeight - 35);
	SuitFill->SetWorldLocation(Chest + Heading.RotateVector(FVector(-150, 70, 45)));
	SuitRim->SetWorldLocation(Chest + Heading.RotateVector(FVector(70, -85, 105)));
	for (UPointLightComponent* L : { SuitFill.Get(), SuitRim.Get() }) if (L->GetVisibleFlag() == bHide) L->SetVisibility(!bHide);

	FindFocus();
	Footsteps(Dt);
}

int32 ABWCharacter::PickShoulder(TArrayView<const float> Reach, float Want, int32 Current)
{
	if (Reach.IsValidIndex(Current) && Current > 0)
	{
		// leave a fallback only when a better one has clearly more room than needed, otherwise the view would hop back and forth
		for (int32 i = 0; i < Current; ++i) if (Reach[i] >= Want * 1.2f) return i;
	}
	if (Reach.IsValidIndex(Current) && Reach[Current] >= Want) return Current;
	int32 Best = 0;
	for (int32 i = 0; i < Reach.Num(); ++i)
	{
		if (Reach[i] >= Want) return i;
		if (Reach[i] > Reach[Best]) Best = i;
	}
	return Best;
}

/** Over-shoulder view: in narrow places the camera first slides behind the head or to the other shoulder and only then comes closer. */
void ABWCharacter::PlaceShoulderCamera(float Dt, float K)
{
	if (K <= 0) { ArmNow = ShoulderArm; SideNow = Shoulders[0]; Side = 0; return; }
	const FVector Pivot = Boom->GetComponentLocation();
	const FRotationMatrix R(GetControlRotation());
	const FVector Back = -R.GetUnitAxis(EAxis::X), Right = R.GetUnitAxis(EAxis::Y), Up = R.GetUnitAxis(EAxis::Z);
	const FCollisionQueryParams Q(SCENE_QUERY_STAT(BWCamera), false, this);
	const FCollisionShape Ball = FCollisionShape::MakeSphere(9);
	auto Free = [&](const FVector& From, const FVector& To)
	{
		FHitResult H;
		return GetWorld()->SweepSingleByChannel(H, From, To, FQuat::Identity, ECC_Camera, Ball, Q) ? (H.bStartPenetrating ? 0.f : H.Distance) : float((To - From).Size());
	};
	auto Behind = [&](float S) -> float
	{
		const FVector P = Pivot + Right * S + Up * ShoulderUp;
		return Free(Pivot, P) < (P - Pivot).Size() - 1 ? 0.f : Free(P, P + Back * ShoulderArm);
	};
	TArray<float, TInlineAllocator<8>> Reach;
	for (float S : Shoulders) Reach.Add(Behind(S));
	Side = PickShoulder(Reach, ShoulderWant, Side);
	const bool bSnap = ViewBlend < .2f || Dt > .2f;
	SideNow = bSnap ? Shoulders[Side] : FMath::FInterpTo(SideNow, Shoulders[Side], Dt, 5.5f);
	const float Room = Behind(SideNow), Goal = Room > 0 ? Room : Reach[Side];   // 0 while sliding past an obstacle
	ArmNow = bSnap || Goal < ArmNow ? FMath::Max(Goal, 0.f) : FMath::FInterpTo(ArmNow, Goal, Dt, 3.5f);
}

void ABWCharacter::FindFocus()
{
	Focus = nullptr;
	const FVector Eye = Boom->GetComponentLocation();
	const FVector Dir = GetControlRotation().Vector();
	float Best = .80f;
	for (TActorIterator<ABWInteractable> It(GetWorld()); It; ++It)
	{
		if (!It->IsUsable()) continue;
		const FVector To = It->FocusPoint() - Eye;
		const float D = To.Size();
		if (D > 230) continue;
		// near objects may sit well off-centre; far ones must be looked at
		const float Aim = FVector::DotProduct(To / FMath::Max(D, 1.f), Dir) + (D < 110 ? .12f : 0.f);
		if (Aim > Best) { Best = Aim; Focus = *It; }
	}
}

void ABWCharacter::Footsteps(float Dt)
{
	if (!GetCharacterMovement()->IsMovingOnGround()) { LastStep = GetActorLocation(); return; }
	StepDistance += FVector::Dist2D(GetActorLocation(), LastStep);
	LastStep = GetActorLocation();
	const float Stride = IsCrouched() ? 62 : bSprint ? 118 : 78;
	if (StepDistance < Stride) return;
	StepDistance = 0;
	FHitResult Hit;
	FCollisionQueryParams Q(NAME_None, true, this);
	const FVector A = GetActorLocation();
	const TArray<TObjectPtr<USoundBase>>* Set = &StepMetal;
	if (GetWorld()->LineTraceSingleByChannel(Hit, A, A - FVector(0, 0, 160), ECC_Visibility, Q) && Hit.GetComponent())
	{
		const FString Name = Hit.GetActor() ? Hit.GetComponent()->GetName() + GetNameSafe(Cast<UStaticMeshComponent>(Hit.GetComponent()) ? Cast<UStaticMeshComponent>(Hit.GetComponent())->GetStaticMesh() : nullptr) : FString();
		if (Name.Contains(TEXT("Cat_")) || Name.Contains(TEXT("Stair")) || Name.Contains(TEXT("Grate")) || Name.Contains(TEXT("Ring"))) Set = &StepGrate;
		else if (Name.Contains(TEXT("PG_Floor")) || Name.Contains(TEXT("Hall_Floor")) || Name.Contains(TEXT("Lab_"))) Set = &StepSolid;
	}
	if (Set->Num()) UGameplayStatics::PlaySoundAtLocation(this, (*Set)[FMath::RandHelper(Set->Num())], A - FVector(0, 0, 80), IsCrouched() ? .22f : bSprint ? .75f : .45f, FMath::FRandRange(.93f, 1.07f));
}
