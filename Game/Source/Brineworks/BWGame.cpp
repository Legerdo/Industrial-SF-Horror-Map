#include "BWGame.h"
#include "BWCharacter.h"
#include "BWInteract.h"
#include "BWMenu.h"
#include "BWSettings.h"
#include "BWStory.h"
#include "BWTestRunner.h"
#include "Brushes/SlateColorBrush.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

bool ABWHud::bHideAll = false;
bool ABWHud::bSkipTitle = false;

ABWGameMode::ABWGameMode()
{
	DefaultPawnClass = ABWCharacter::StaticClass();
	HUDClass = ABWHud::StaticClass();
}

void ABWGameMode::StartPlay()
{
	Super::StartPlay();
	FString Route;
	if (FParse::Value(FCommandLine::Get(), TEXT("BWRoute="), Route))
	{
		// a scripted run always measures the default settings, whatever the player has saved
		UBWSettings::bNoSave = true;
		if (UBWSettings* Set = UBWSettings::Get()) { Set->SetToDefaults(); Set->ApplyNonResolutionSettings(); }
		ABWTestRunner* Runner = GetWorld()->SpawnActor<ABWTestRunner>();
		Runner->Load(Route);
	}
}


ABWHud::ABWHud()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = true;
}

void ABWHud::BeginPlay()
{
	Super::BeginPlay();
	if (!GEngine || !GEngine->GameViewport || !FSlateApplication::IsInitialized()) return;
	TWeakObjectPtr<APlayerController> PC = GetOwningPlayerController();
	TWeakObjectPtr<UWorld> World = GetWorld();
	auto Hero = [PC] { return PC.IsValid() ? Cast<ABWCharacter>(PC->GetPawn()) : nullptr; };
	auto Story = [World] { return World.IsValid() ? World->GetSubsystem<UBWStory>() : nullptr; };
	const FLinearColor Ink = BWStyle::Ink.CopyWithNewOpacity(.92f), Soft(.62f, .66f, .62f, .85f), Amber = BWStyle::Amber;
	auto Shown = [this](bool b) { return b && !ABWHud::bHideAll && MenuPage() == EBWPage::None && !bTitle ? EVisibility::HitTestInvisible : EVisibility::Collapsed; };
	auto Font = [](const TCHAR* Face, float Size) { return TAttribute<FSlateFontInfo>::CreateLambda([Face, Size] { static const float K[] = { .88f, 1.f, 1.24f }; const UBWSettings* S = UBWSettings::Get(); return BWStyle::Font(Face, Size * K[S ? FMath::Clamp(S->TextSize, 0, 2) : 1]); }); };
	static const FSlateColorBrush White(FLinearColor::White);
	auto On = [](bool UBWSettings::* M) { const UBWSettings* S = UBWSettings::Get(); return !S || S->*M; };

	// every control on one line along the lower edge; the plate keeps it readable above a brightly lit floor
	static const FSlateRoundedBoxBrush Plate(FLinearColor(.004f, .005f, .005f, .62f), 6.f);
	TSharedRef<SHorizontalBox> Strip = SNew(SHorizontalBox);
	const TArray<FBWControl>& Table = UBWSettings::Controls();
	for (int32 i = 0; i < Table.Num(); ++i)
	{
		Strip->AddSlot().AutoWidth().VAlign(VAlign_Center)[ BWStyle::Caps(i, 11.5f) ];
		Strip->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(7, 0, i + 1 < Table.Num() ? 22 : 0, 0)
		[ SNew(STextBlock).Font(BWStyle::Font(TEXT("Regular"), 13)).ColorAndOpacity(FLinearColor(.88f, .90f, .86f, 1)).ShadowOffset(FVector2D(1, 1)).ShadowColorAndOpacity(FLinearColor(0, 0, 0, .9f)).Text(FText::FromString(Table[i].Label)) ];
	}

	SAssignNew(Overlay, SOverlay)
	+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
	[
		SNew(SBox).WidthOverride(3).HeightOverride(3).Visibility_Lambda([=] { ABWCharacter* H = Hero(); return Shown(H && !H->IsReading() && On(&UBWSettings::bShowCrosshair)); })
		[ SNew(SImage).Image(&White).ColorAndOpacity(FLinearColor(1, 1, 1, .45f)) ]
	]
	+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(48, 40)
	[
		SNew(SHorizontalBox).Visibility_Lambda([=] { return Shown(On(&UBWSettings::bShowObjective)); })
		+ SHorizontalBox::Slot().AutoWidth()[ SNew(SBox).WidthOverride(2)[ SNew(SImage).Image(&White).ColorAndOpacity(Amber) ] ]
		+ SHorizontalBox::Slot().AutoWidth().Padding(12, 1)
		[
			SNew(STextBlock).Font(Font(TEXT("Regular"), 14)).ColorAndOpacity(Soft).ShadowOffset(FVector2D(1, 1)).ShadowColorAndOpacity(FLinearColor(0, 0, 0, .8f)).WrapTextAt(560)
			.Text_Lambda([=] { UBWStory* S = Story(); return S ? S->Objective() : FText::GetEmpty(); })
		]
	]
	+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(48, 40)
	[
		SNew(STextBlock).Font(BWStyle::Font(TEXT("Regular"), 12)).ColorAndOpacity(Soft).ShadowOffset(FVector2D(1, 1)).ShadowColorAndOpacity(FLinearColor(0, 0, 0, .8f))
		.Visibility_Lambda([=] { const UBWSettings* S = UBWSettings::Get(); return Shown(S && S->bShowFrameRate); })
		.Text_Lambda([this] { return FText::FromString(FString::Printf(TEXT("%.0f fps   %.1f ms"), 1000 / FMath::Max(.1f, FrameMs), FrameMs)); })
	]
	+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 186)
	[
		SNew(SHorizontalBox).Visibility_Lambda([=] { ABWCharacter* H = Hero(); return Shown(H && H->Focused() && !H->IsReading()); })
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ BWStyle::Caps(BWStyle::ControlIndex(TEXT("Use")), 14) ]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(11, 0, 0, 0)
		[
			SNew(STextBlock).Font(Font(TEXT("Bold"), 15)).ShadowOffset(FVector2D(1, 1)).ShadowColorAndOpacity(FLinearColor(0, 0, 0, .9f))
			.ColorAndOpacity_Lambda([=] { ABWCharacter* H = Hero(); return FSlateColor(H && H->Focused() && H->Focused()->IsLocked() ? Soft : Ink); })
			.Text_Lambda([=] { ABWCharacter* H = Hero(); return H && H->Focused() ? H->Focused()->Prompt : FText::GetEmpty(); })
		]
	]
	+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 104)
	[
		SNew(STextBlock).Font(Font(TEXT("Regular"), 17)).ColorAndOpacity(Ink).Justification(ETextJustify::Center).ShadowOffset(FVector2D(1, 1)).ShadowColorAndOpacity(FLinearColor(0, 0, 0, .95f)).WrapTextAt(900)
		.Visibility_Lambda([=] { return Shown(true); }).Text_Lambda([=] { UBWStory* S = Story(); return S ? S->Message() : FText::GetEmpty(); })
	]
	+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 30)
	[
		SNew(SBorder).BorderImage(&Plate).Padding(FMargin(18, 8)).Visibility_Lambda([=] { ABWCharacter* H = Hero(); return Shown(H && !H->IsReading() && On(&UBWSettings::bShowKeys)); })[ Strip ]
	]
	+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
	[
		SNew(SBorder).BorderImage(&White).BorderBackgroundColor(FLinearColor(.006f, .008f, .008f, .93f)).Padding(FMargin(52, 42))
		.Visibility_Lambda([=] { ABWCharacter* H = Hero(); return Shown(H && H->IsReading()); })
		[
			SNew(SBox).WidthOverride(740)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[ SNew(STextBlock).Font(Font(TEXT("Bold"), 19)).ColorAndOpacity(Amber).Text_Lambda([=] { ABWCharacter* H = Hero(); return H ? H->ReaderTitle : FText::GetEmpty(); }) ]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 20)[ SNew(STextBlock).Font(Font(TEXT("Regular"), 15)).ColorAndOpacity(Ink).AutoWrapText(true).LineHeightPercentage(1.3f).Text_Lambda([=] { ABWCharacter* H = Hero(); return H ? H->ReaderBody : FText::GetEmpty(); }) ]
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth()[ BWStyle::Caps(BWStyle::ControlIndex(TEXT("Use")), 11) ]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(9, 0, 0, 0)[ SNew(STextBlock).Font(BWStyle::Font(TEXT("Regular"), 12)).ColorAndOpacity(Soft).Text(FText::FromString(TEXT("닫기"))) ]
				]
			]
		]
	];
	GEngine->GameViewport->AddViewportWidgetContent(Overlay.ToSharedRef(), 5);

	SAssignNew(Menu, SBWMenu, this);
	Menu->OnApplied = [Hero] { if (ABWCharacter* H = Hero()) H->ApplySettings(); };
	GEngine->GameViewport->AddViewportWidgetContent(Menu.ToSharedRef(), 20);
	SAssignNew(Curtain, SImage).Image(&White).Visibility_Lambda([this] { return Shade > .001f ? EVisibility::HitTestInvisible : EVisibility::Collapsed; }).ColorAndOpacity_Lambda([this] { return FSlateColor(FLinearColor(0, 0, 0, FMath::SmoothStep(0.f, 1.f, Shade))); });
	GEngine->GameViewport->AddViewportWidgetContent(Curtain.ToSharedRef(), 30);
	Device = MakeShared<FBWDevice>();
	FSlateApplication::Get().RegisterInputPreProcessor(Device);

	const bool bRoute = FString(FCommandLine::Get()).Contains(TEXT("BWRoute="));
	if (bRoute) Shade = 0;
	else
	{
		GAreScreenMessagesEnabled = false;      // engine notes belong in test runs, not in front of a player
		if (!bSkipTitle) ShowTitle();
	}
	bSkipTitle = false;
}

void ABWHud::EndPlay(const EEndPlayReason::Type Reason)
{
	if (GEngine && GEngine->GameViewport)
		for (const TSharedPtr<SWidget>& W : { TSharedPtr<SWidget>(Overlay), TSharedPtr<SWidget>(Menu), TSharedPtr<SWidget>(Curtain) }) if (W) GEngine->GameViewport->RemoveViewportWidgetContent(W.ToSharedRef());
	if (Device && FSlateApplication::IsInitialized()) FSlateApplication::Get().UnregisterInputPreProcessor(Device);
	Overlay.Reset();
	Menu.Reset();
	Curtain.Reset();
	Device.Reset();
	Super::EndPlay(Reason);
}

EBWPage ABWHud::MenuPage() const { return Menu ? Menu->Page() : EBWPage::None; }

void ABWHud::MenuInput(bool bOn)
{
	APlayerController* PC = GetOwningPlayerController();
	if (!PC || !Menu) return;
	PC->FlushPressedKeys();
	if (bOn)
	{
		FInputModeUIOnly M;
		M.SetWidgetToFocus(Menu);
		M.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		PC->SetInputMode(M);
	}
	else PC->SetInputMode(FInputModeGameOnly());
	PC->SetShowMouseCursor(bOn);
}

void ABWHud::ShowTitle()
{
	bTitle = true;
	Shot = -1;
	Shade = 1;
	Menu->Open(EBWPage::Title);
	MenuInput(true);
}

void ABWHud::StartGame()
{
	if (Then) return;
	ShadeRate = .9f;
	Then = [this]
	{
		bTitle = false;
		Menu->Open(EBWPage::None);
		APlayerController* PC = GetOwningPlayerController();
		if (PC && PC->GetPawn()) PC->SetViewTarget(PC->GetPawn());
		if (Camera) { Camera->Destroy(); Camera = nullptr; }
		MenuInput(false);
		ShadeRate = .45f;
	};
}

void ABWHud::OpenPause()
{
	if (bTitle || bEnded || Then || !Menu || MenuPage() != EBWPage::None || FPlatformTime::Seconds() - ClosedAt < .3) return;      // a held Esc must not open it again at once
	Menu->Open(EBWPage::Pause);
	MenuInput(true);
	UGameplayStatics::SetGamePaused(this, true);
}

void ABWHud::CloseMenu()
{
	if (!Menu || bTitle) return;
	Menu->Open(EBWPage::None);
	ClosedAt = FPlatformTime::Seconds();
	UGameplayStatics::SetGamePaused(this, false);
	MenuInput(false);
}

void ABWHud::Restart(bool bToTitle)
{
	if (Then) return;
	ShadeRate = 1.4f;
	Then = [this, bToTitle]
	{
		bSkipTitle = !bToTitle;
		UGameplayStatics::OpenLevel(this, FName(*UGameplayStatics::GetCurrentLevelName(this)));
	};
}

void ABWHud::Quit()
{
	if (Then) return;
	ShadeRate = 1.8f;
	Then = [this] { UKismetSystemLibrary::QuitGame(this, GetOwningPlayerController(), EQuitPreference::Quit, false); };
}

/** Slow moves through the real, running level behind the title. */
void ABWHud::TitleCamera(float Dt)
{
	struct FMove { FVector A, B; FRotator Ra, Rb; float Fov; };
	static const FMove Moves[] = {
		{ { 1120, 560, -235 }, { 1215, 690, -205 }, { 13, 37, 0 }, { 17, 40, 0 }, 68 },        // separator hall from below
		{ { 120, 40, 158 }, { 330, 20, 150 }, { -2, -7, 0 }, { -2, -5, 0 }, 62 },               // spine corridor
		{ { 2790, 2060, 625 }, { 2700, 2110, 618 }, { -9, 196, 0 }, { -8, 200, 0 }, 66 },       // hall from the control gallery
		{ { 1080, 66, -243 }, { 1215, 62, -243 }, { -2, -15, 0 }, { -1, -12, 0 }, 62 } };      // pump gallery and its leak
	constexpr float Length = 15, Dip = 1.1f;
	APlayerController* PC = GetOwningPlayerController();
	if (!PC || !PC->GetPawn()) return;
	if (!Camera)
	{
		Camera = GetWorld()->SpawnActor<ACameraActor>();
		Camera->GetCameraComponent()->bConstrainAspectRatio = false;
	}
	ShotTime += Dt;
	const bool bCut = Shot < 0 || ShotTime > Length;
	if (bCut) { Shot = (Shot + 1) % UE_ARRAY_COUNT(Moves); ShotTime = 0; }
	const FMove& M = Moves[Shot];
	const float T = ShotTime / Length;
	Camera->SetActorLocationAndRotation(FMath::Lerp(M.A, M.B, T), FMath::Lerp(M.Ra, M.Rb, T));
	Camera->GetCameraComponent()->SetFieldOfView(M.Fov);
	if (PC->GetViewTarget() != Camera) PC->SetViewTarget(Camera);
	if (bCut && PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
	if (!Then) Shade = 1 - FMath::Clamp(FMath::Min(ShotTime - .25f, Length - ShotTime) / Dip, 0.f, 1.f);
}

void ABWHud::Tick(float)
{
	Super::Tick(FApp::GetDeltaTime());
	if (!Menu) return;
	const float Dt = FMath::Min(float(FApp::GetDeltaTime()), .1f);      // real time: menus also move while the game is paused
	FrameMs = FMath::Lerp(FrameMs, float(FApp::GetDeltaTime() * 1000), .06f);
	if (bTitle) TitleCamera(Dt);
	if (Then)
	{
		Shade = FMath::Min(1.f, Shade + Dt * ShadeRate);
		if (Shade >= 1) { const TFunction<void()> F = MoveTemp(Then); Then = nullptr; F(); }
	}
	else if (!bTitle) Shade = FMath::Max(0.f, Shade - Dt * ShadeRate);
	// the menu keeps the keyboard even after a click beside it or a change of window
	if (MenuPage() != EBWPage::None && !Menu->HasKeyboardFocus() && FSlateApplication::Get().IsActive()) FSlateApplication::Get().SetKeyboardFocus(Menu, EFocusCause::SetDirectly);

	const UBWStory* S = GetWorld()->GetSubsystem<UBWStory>();
	if (!bEnded && S && S->Has(UBWStory::Escaped) && (EndClock += Dt) > 2.5f)
	{
		bEnded = true;
		Menu->Open(EBWPage::Ending);
		MenuInput(true);
	}
}
