#include "BWInteract.h"
#include "BWCharacter.h"
#include "BWStory.h"
#include "Components/StaticMeshComponent.h"
#include "Kismet/GameplayStatics.h"

ABWInteractable::ABWInteractable()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);
	Prompt = FText::FromString(TEXT("사용"));
	LockedText = FText::FromString(TEXT("작동하지 않는다"));
}

void ABWInteractable::BeginPlay()
{
	Super::BeginPlay();
	if (UBWStory* Story = UBWStory::Get(this)) Handle = Story->OnEvent.AddUObject(this, &ABWInteractable::OnStoryEvent);
}

void ABWInteractable::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UBWStory* Story = UBWStory::Get(this)) Story->OnEvent.Remove(Handle);
	Super::EndPlay(Reason);
}

bool ABWInteractable::IsLocked() const
{
	const UBWStory* Story = UBWStory::Get(this);
	return Story && !Story->HasAll(Requires);
}

bool ABWInteractable::Use(AActor* User)
{
	if (!IsUsable()) return false;
	if (IsLocked())
	{
		PlayAt(LockedSound);
		if (UBWStory* Story = UBWStory::Get(this)) Story->Say(LockedText, 4.f);
		return false;
	}
	PlayAt(UseSound);
	OnUsed(User);
	return true;
}

void ABWInteractable::Complete()
{
	bDone = true;
	if (UBWStory* Story = UBWStory::Get(this)) Story->Fire(Event);
}

void ABWInteractable::PlayAt(USoundBase* Sound) const
{
	if (Sound) UGameplayStatics::PlaySoundAtLocation(this, Sound, FocusPoint(), 1.f, FMath::FRandRange(.96f, 1.04f), 0.f, Attenuation);
}

// ---------------------------------------------------------------- door
static UStaticMeshComponent* MakeMesh(AActor* Owner, USceneComponent* Parent, const TCHAR* Name)
{
	UStaticMeshComponent* C = Owner->CreateDefaultSubobject<UStaticMeshComponent>(Name);
	C->SetupAttachment(Parent);
	C->SetMobility(EComponentMobility::Movable);
	return C;
}

ABWDoor::ABWDoor()
{
	LeafA = MakeMesh(this, Root, TEXT("LeafA"));
	LeafB = MakeMesh(this, Root, TEXT("LeafB"));
	Status = MakeMesh(this, Root, TEXT("Status"));
	StatusBack = MakeMesh(this, Root, TEXT("StatusBack"));
	Status->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	StatusBack->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Prompt = FText::FromString(TEXT("문 열기"));
	LockedText = FText::FromString(TEXT("잠겨 있다"));
}

void ABWDoor::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	RefreshStatus();
}

void ABWDoor::BeginPlay()
{
	Super::BeginPlay();
	BaseA = LeafA->GetRelativeTransform();
	BaseB = LeafB->GetRelativeTransform();
	if (bStartOpen) { bOpen = true; Alpha = 1; Pose(); }
	RefreshStatus();
}

void ABWDoor::RefreshStatus()
{
	// custom data 5..7 tints the emissive status bar: red locked, amber usable, cool white open
	const FLinearColor C = bOpen ? FLinearColor(.55f, .8f, 1.f) : IsLocked() ? FLinearColor(1.f, .06f, .03f) : FLinearColor(1.f, .55f, .12f);
	for (UStaticMeshComponent* S : { Status.Get(), StatusBack.Get() })
	{
		S->SetCustomPrimitiveDataVector3(5, FVector(C.R, C.G, C.B));
	}
}

void ABWDoor::OnUsed(AActor* User)
{
	bOpen = true;
	if (User && Motion == EBWDoorMotion::Swing)
	{
		SwingSign = GetActorTransform().InverseTransformPosition(User->GetActorLocation()).Y > 0 ? -1.f : 1.f;
	}
	SetActorTickEnabled(true);
	RefreshStatus();
}

void ABWDoor::OnStoryEvent(FName Name)
{
	if (!OpenOn.IsNone() && Name == OpenOn && !bOpen) { PlayAt(UseSound); OnUsed(nullptr); }
	RefreshStatus();
}

void ABWDoor::Tick(float Dt)
{
	Super::Tick(Dt);
	if (Alpha >= 1.f) { SetActorTickEnabled(false); return; }
	Alpha = FMath::Min(1.f, Alpha + Dt / FMath::Max(.05f, Seconds));
	Pose();
	if (Alpha >= 1.f) Complete();
}

void ABWDoor::Pose()
{
	// the locking lug releases first, then the leaves run and settle
	const float Release = FMath::SmoothStep(0.f, .16f, Alpha) * .03f;
	const float Run = FMath::InterpEaseInOut(0.f, 1.f, FMath::Clamp((Alpha - .22f) / .78f, 0.f, 1.f), 2.2f);
	const float K = FMath::Max(Release, Run);
	if (Motion == EBWDoorMotion::Swing)
	{
		LeafA->SetRelativeRotation(BaseA.GetRotation() * FQuat(FVector::UpVector, FMath::DegreesToRadians(Travel * SwingSign * Run)));
		return;
	}
	LeafA->SetRelativeLocation(BaseA.GetLocation() + FVector(-Travel * K, 0, 0));
	if (Motion == EBWDoorMotion::SplitSlide) LeafB->SetRelativeLocation(BaseB.GetLocation() + FVector(Travel * K, 0, 0));
}

// ---------------------------------------------------------------- lever / valve
ABWLever::ABWLever()
{
	Handle_ = MakeMesh(this, Root, TEXT("Handle"));
	FocusOffset = FVector::ZeroVector;
}

void ABWLever::OnUsed(AActor* User)
{
	if (bMoving) return;
	bMoving = true;
	Base = Handle_->GetRelativeRotation().Quaternion();
	SetActorTickEnabled(true);
}

void ABWLever::Tick(float Dt)
{
	Super::Tick(Dt);
	if (!bMoving || bDone) { SetActorTickEnabled(false); return; }
	Alpha = FMath::Min(1.f, Alpha + Dt / FMath::Max(.05f, Seconds));
	const float K = FMath::InterpEaseInOut(0.f, 1.f, Alpha, 1.8f);
	Handle_->SetRelativeRotation(Base * FRotator(Turn.Pitch * K, Turn.Yaw * K, Turn.Roll * K).Quaternion());
	if (Alpha >= 1.f)
	{
		Complete();
		if (!DoneText.IsEmpty()) if (UBWStory* Story = UBWStory::Get(this)) Story->Say(DoneText, 6.f);
	}
}

void ABWTerminal::OnUsed(AActor* User)
{
	if (ABWCharacter* C = Cast<ABWCharacter>(User)) C->OpenReader(Title, Body);
	if (UBWStory* Story = UBWStory::Get(this)) Story->Fire(Event);
}
