#include "BWMenu.h"
#include "BWGame.h"
#include "BWSettings.h"
#include "Brushes/SlateColorBrush.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Fonts/CompositeFont.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "RHI.h"
#include "Rendering/DrawElements.h"
#include "Sound/SoundBase.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/Layout/SWidgetSwitcher.h"
#include "Widgets/Text/STextBlock.h"

#define T_(x) FText::FromString(TEXT(x))

bool FBWDevice::bPad = false;

// ---------------------------------------------------------------- look
FSlateFontInfo BWStyle::Font(const TCHAR* Weight, float Size, int32 Spacing)
{
	// The Korean system font of Windows has real weights; it is read from the player's own system, not shipped. Without it the engine's font is used.
	auto Load = [](const TCHAR* File) -> TSharedPtr<const FCompositeFont>
	{
		const FString Path = FPlatformMisc::GetEnvironmentVariable(TEXT("WINDIR")) / TEXT("Fonts") / File;
		return IFileManager::Get().FileExists(*Path) ? MakeShared<FStandaloneCompositeFont>(NAME_None, Path, EFontHinting::None, EFontLoadingPolicy::LazyLoad) : TSharedPtr<const FCompositeFont>();
	};
	static const TSharedPtr<const FCompositeFont> Light = Load(TEXT("malgunsl.ttf")), Regular = Load(TEXT("malgun.ttf")), Bold = Load(TEXT("malgunbd.ttf"));
	const FString W(Weight);
	const TSharedPtr<const FCompositeFont>& F = W == TEXT("Bold") ? Bold : W == TEXT("Light") ? Light : Regular;
	FSlateFontInfo I = F ? FSlateFontInfo(F, Size) : FCoreStyle::GetDefaultFontStyle(Weight, Size);
	I.LetterSpacing = Spacing;
	return I;
}

FSlateFontInfo BWStyle::Mark(float Size, int32 Spacing)
{
	FSlateFontInfo I = FCoreStyle::GetDefaultFontStyle("Light", Size);
	I.LetterSpacing = Spacing;
	return I;
}

TSharedRef<SWidget> BWStyle::Cap(const FText& Text, float Size)
{
	static const FSlateRoundedBoxBrush Brush(FLinearColor(.015f, .018f, .018f, .62f), 4.f, FLinearColor(.62f, .66f, .62f, .55f), 1.f);
	return SNew(SBorder).BorderImage(&Brush).Padding(FMargin(Size * .62f, Size * .16f)).VAlign(VAlign_Center)
	[ SNew(STextBlock).Font(Font(TEXT("Bold"), Size)).ColorAndOpacity(Ink).Text(Text) ];
}

int32 BWStyle::ControlIndex(FName Action)
{
	return UBWSettings::Controls().IndexOfByPredicate([Action](const FBWControl& C) { return C.Action == Action; });
}

TSharedRef<SWidget> BWStyle::Caps(int32 Control, float Size, int32 Fixed)
{
	const FBWControl& C = UBWSettings::Controls()[Control];
	auto Line = [Size](const TArray<FKey>& Keys)
	{
		TSharedRef<SHorizontalBox> B = SNew(SHorizontalBox);
		for (int32 i = 0; i < Keys.Num(); ++i) B->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(i ? 3 : 0, 0, 0, 0)[ Cap(UBWSettings::KeyName(Keys[i]), Size) ];
		return B;
	};
	if (Fixed >= 0) return Line(Fixed ? C.Pad : C.Keys);
	return SNew(SWidgetSwitcher).WidgetIndex_Lambda([] { return FBWDevice::bPad ? 1 : 0; })
	+ SWidgetSwitcher::Slot()[ Line(C.Keys) ]
	+ SWidgetSwitcher::Slot()[ Line(C.Pad) ];
}

// ---------------------------------------------------------------- pages
void SBWMenu::Construct(const FArguments&, ABWHud* InHud)
{
	Hud = InHud;
	ChildSlot[ SAssignNew(Body, SBox) ];
	SetVisibility(EVisibility::Collapsed);
}

void SBWMenu::Open(EBWPage P)
{
	Stack.Reset();
	StackAt.Reset();
	Now = P;
	At = 0;
	Rebuild();
}

void SBWMenu::Push(EBWPage P)
{
	Stack.Add(Now);
	StackAt.Add(At);
	Now = P;
	At = 0;
	if (P == EBWPage::Settings) TabAt = 0;
	Rebuild();
}

void SBWMenu::Back()
{
	if (Now == EBWPage::Confirm)
	{
		TFunction<void()> F = MoveTemp(No);
		No = nullptr; Yes = nullptr; Deadline = 0;
		if (F) F();
	}
	if (Now == EBWPage::Settings) if (UBWSettings* S = UBWSettings::Get())
	{
		if (bDirtyDisplay) { S->RevertVideoMode(); bDirtyDisplay = false; }
		S->SaveSettings();
	}
	if (Stack.Num())
	{
		Now = Stack.Pop();
		At = StackAt.Pop();
		Rebuild();
		Sound(TEXT("S_UI"), .5f);
	}
	else if (Now == EBWPage::Pause) Hud->CloseMenu();
}

void SBWMenu::SetTab(int32 T)
{
	TabAt = (T + 4) % 4;
	At = 0;
	Rebuild();
	Sound(TEXT("S_UI"), .6f);
}

void SBWMenu::Ask(const FText& Q, TFunction<void()> InYes, TFunction<void()> InNo, float Seconds)
{
	Question = Q;
	Yes = MoveTemp(InYes);
	No = MoveTemp(InNo);
	Deadline = Seconds > 0 ? FPlatformTime::Seconds() + Seconds : 0;
	Push(EBWPage::Confirm);
	At = 1;
	Rebuild();
}

void SBWMenu::Sound(const TCHAR* Name, float Volume)
{
	if (USoundBase* S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Audio/%s.%s"), Name, Name), nullptr, LOAD_NoWarn | LOAD_Quiet))
		if (Hud) UGameplayStatics::PlaySound2D(Hud, S, Volume, 1, 0, nullptr, nullptr, true);
}

void SBWMenu::FillRows()
{
	Rows.Reset();
	auto Add = [this](const FText& Label, const FText& Hint, TFunction<void()> Go) { FRow R; R.Label = Label; R.Hint = Hint; R.Go = MoveTemp(Go); Rows.Add(MoveTemp(R)); };
	auto Leave = [this]
	{
		Ask(T_("게임을 종료하시겠습니까?"), [this] { Hud->Quit(); });
	};
	switch (Now)
	{
	case EBWPage::Main:
		Add(T_("탐사 시작"), T_("승무원 로크에서 시작한다. 전원이 끊긴 시설을 지나 제어실까지 간다"), [this] { Hud->StartGame(); });
		Add(T_("설정"), T_("그래픽, 소리, 조작, 화면 표시"), [this] { Push(EBWPage::Settings); });
		Add(T_("조작키"), T_("키보드·마우스와 게임패드의 모든 조작"), [this] { Push(EBWPage::Controls); });
		Add(T_("게임 종료"), T_("바탕 화면으로 나간다"), Leave);
		break;
	case EBWPage::Pause:
		Add(T_("계속하기"), T_("탐사로 돌아간다"), [this] { Hud->CloseMenu(); });
		Add(T_("설정"), T_("그래픽, 소리, 조작, 화면 표시"), [this] { Push(EBWPage::Settings); });
		Add(T_("조작키"), T_("키보드·마우스와 게임패드의 모든 조작"), [this] { Push(EBWPage::Controls); });
		Add(T_("처음부터 다시"), T_("승무원 로크에서 다시 시작한다"), [this] { Ask(T_("처음부터 다시 시작하시겠습니까?\n지금까지의 진행은 사라집니다."), [this] { Hud->Restart(false); }); });
		Add(T_("타이틀로"), T_("탐사를 끝내고 타이틀 화면으로 간다"), [this] { Ask(T_("타이틀 화면으로 나가시겠습니까?\n지금까지의 진행은 사라집니다."), [this] { Hud->Restart(true); }); });
		Add(T_("게임 종료"), T_("바탕 화면으로 나간다"), Leave);
		break;
	case EBWPage::Ending:
		Add(T_("타이틀로"), FText::GetEmpty(), [this] { Hud->Restart(true); });
		Add(T_("게임 종료"), FText::GetEmpty(), [this] { Hud->Quit(); });
		break;
	case EBWPage::Confirm:
		Add(T_("예"), FText::GetEmpty(), [this] { TFunction<void()> F = MoveTemp(Yes); No = nullptr; Yes = nullptr; Deadline = 0; Back(); if (F) F(); });
		Add(T_("아니요"), FText::GetEmpty(), [this] { Back(); });
		break;
	case EBWPage::Settings: FillSettings(); break;
	default: break;
	}
}

void SBWMenu::FillSettings()
{
	UBWSettings* S = UBWSettings::Get();
	if (!S) return;
	auto Add = [this](const TCHAR* Label, const TCHAR* Hint, TFunction<FText()> Value, TFunction<void(int32)> Step, TFunction<float()> Fill = nullptr) -> FRow&
	{
		FRow R; R.Label = FText::FromString(Label); R.Hint = FText::FromString(Hint); R.Value = MoveTemp(Value); R.Step = MoveTemp(Step); R.Fill = MoveTemp(Fill);
		return Rows[Rows.Add(MoveTemp(R))];
	};
	auto Flag = [&](const TCHAR* Label, const TCHAR* Hint, bool UBWSettings::* M) { Add(Label, Hint, [S, M] { return S->*M ? T_("켬") : T_("끔"); }, [this, S, M](int32) { S->*M = !(S->*M); Changed(); }); };
	auto Slide = [&](const TCHAR* Label, const TCHAR* Hint, float UBWSettings::* M, float Lo, float Hi, float By, const TCHAR* Unit, float Show)
	{
		Add(Label, Hint, [S, M, Unit, Show] { return FText::FromString(FString::Printf(TEXT("%d%s"), FMath::RoundToInt(S->*M * Show), Unit)); },
			[this, S, M, Lo, Hi, By](int32 D) { S->*M = FMath::Clamp(FMath::RoundToFloat((S->*M + D * By) / By) * By, Lo, Hi); Changed(); }, [S, M, Lo, Hi] { return (S->*M - Lo) / (Hi - Lo); });
	};
	auto Level = [&](const TCHAR* Label, const TCHAR* Hint, int32 Lo, TFunction<int32()> Get, TFunction<void(int32)> Set)
	{
		Add(Label, Hint, [Get] { static const TCHAR* N[] = { TEXT("낮음"), TEXT("중간"), TEXT("높음"), TEXT("매우 높음"), TEXT("시네마틱") }; return FText::FromString(N[FMath::Clamp(Get(), 0, 4)]); },
			[this, Get, Set, Lo](int32 D) { const int32 N = 5 - Lo; Set(Lo + (Get() - Lo + D + N) % N); Changed(); });
	};

	if (TabAt == 0)
	{
		Add(TEXT("화면 모드"), TEXT("전체 화면(테두리 없음)은 다른 창으로 바로 넘어갈 수 있다"), [S]
			{
				const EWindowMode::Type M = S->GetFullscreenMode();
				return M == EWindowMode::Fullscreen ? T_("전체 화면(독점)") : M == EWindowMode::WindowedFullscreen ? T_("전체 화면(테두리 없음)") : T_("창");
			}, [this, S](int32 D) { S->SetFullscreenMode(EWindowMode::ConvertIntToWindowMode((int32(S->GetFullscreenMode()) + D + 3) % 3)); bDirtyDisplay = true; Rebuild(); });
		Add(TEXT("해상도"), TEXT("테두리 없는 전체 화면은 항상 모니터의 해상도를 쓴다"), [S]
			{
				const FIntPoint R = S->GetFullscreenMode() == EWindowMode::WindowedFullscreen ? S->GetDesktopResolution() : S->GetScreenResolution();
				return FText::FromString(FString::Printf(TEXT("%d × %d"), R.X, R.Y));
			}, [this, S](int32 D)
			{
				if (S->GetFullscreenMode() == EWindowMode::WindowedFullscreen) return;
				TArray<FIntPoint> All;
				UKismetSystemLibrary::GetSupportedFullscreenResolutions(All);
				for (FIntPoint P : { FIntPoint(1280, 720), FIntPoint(1600, 900), FIntPoint(1920, 1080), FIntPoint(2560, 1440) }) All.AddUnique(P);
				const FIntPoint Desk = S->GetDesktopResolution();
				All.RemoveAll([Desk](const FIntPoint& P) { return P.X < 1280 || P.Y < 720 || P.X > Desk.X || P.Y > Desk.Y; });
				All.Sort([](const FIntPoint& A, const FIntPoint& B) { return A.X != B.X ? A.X < B.X : A.Y < B.Y; });
				if (!All.Num()) return;
				const FIntPoint R = S->GetScreenResolution();
				int32 i = All.IndexOfByKey(R);
				if (i == INDEX_NONE) { i = 0; while (i < All.Num() - 1 && All[i].X < R.X) ++i; } else i = (i + D + All.Num()) % All.Num();
				S->SetScreenResolution(All[i]);
				bDirtyDisplay = true;
				Rebuild();
			});
		if (bDirtyDisplay) Add(TEXT("화면 설정 적용"), TEXT("새 화면 모드와 해상도로 바꾼다. 15초 안에 확인하지 않으면 되돌린다"), nullptr, nullptr).Go = [this, S]
			{
				bDirtyDisplay = false;
				S->ApplyResolutionSettings(false);
				At = 0;
				Ask(T_("이 화면 설정을 유지하시겠습니까?"), [S] { S->ConfirmVideoMode(); S->SaveSettings(); }, [S] { S->RevertVideoMode(); S->ApplyResolutionSettings(false); }, 15);
			};
		Add(TEXT("그래픽 품질"), TEXT("아래 항목을 한 번에 바꾼다. 하나라도 따로 바꾸면 사용자 지정이 된다"), [S]
			{
				static const TCHAR* N[] = { TEXT("사용자 지정"), TEXT("성능"), TEXT("균형"), TEXT("품질"), TEXT("시네마틱") };
				return FText::FromString(N[S->CurrentPreset() + 1]);
			}, [this, S](int32 D) { const int32 P = S->CurrentPreset(); S->SetPreset(P < 0 ? 2 : (P + D + 4) % 4); Changed(); });
		Slide(TEXT("렌더링 배율"), TEXT("장면을 이 비율로 그린 뒤 TSR로 화면 해상도까지 복원한다. 성능에 가장 크게 영향을 준다"), &UBWSettings::RenderScale, 50, 100, 5, TEXT("%"), 1);
		Level(TEXT("전역 조명 (Lumen)"), TEXT("빛이 벽과 바닥에서 되튀는 계산. 하드웨어 레이 트레이싱을 쓴다"), 2, [S] { return S->GetGlobalIlluminationQuality(); }, [S](int32 V) { S->SetGlobalIlluminationQuality(V); });
		Level(TEXT("반사 (Lumen)"), TEXT("젖은 바닥, 금속, 유리에 비치는 장면"), 2, [S] { return S->GetReflectionQuality(); }, [S](int32 V) { S->SetReflectionQuality(V); });
		Add(TEXT("레이 트레이싱 조명 계산"), TEXT("광선이 닿은 곳의 빛을 구하는 방법. 전체는 가장 정확하지만 매우 무겁다"), [S] { static const TCHAR* N[] = { TEXT("표면 캐시"), TEXT("반사는 실제 재질"), TEXT("전체 실제 재질") }; return FText::FromString(N[FMath::Clamp(S->HitLighting, 0, 2)]); },
			[this, S](int32 D) { S->HitLighting = (S->HitLighting + D + 3) % 3; Changed(); });
		Level(TEXT("그림자 (MegaLights)"), TEXT("모든 조명의 그림자를 함께 계산하는 정밀도"), 2, [S] { return S->GetShadowQuality(); }, [S](int32 V) { S->SetShadowQuality(V); });
		Level(TEXT("텍스처"), TEXT("표면 그림의 선명도. 그래픽 메모리를 쓴다"), 0, [S] { return S->GetTextureQuality(); }, [S](int32 V) { S->SetTextureQuality(V); });
		Level(TEXT("효과"), TEXT("증기, 불꽃, 먼지, 물방울"), 0, [S] { return S->GetVisualEffectQuality(); }, [S](int32 V) { S->SetVisualEffectQuality(V); });
		Level(TEXT("후처리"), TEXT("빛 번짐과 화면 마무리"), 0, [S] { return S->GetPostProcessingQuality(); }, [S](int32 V) { S->SetPostProcessingQuality(V); });
		Level(TEXT("안티에일리어싱 (TSR)"), TEXT("가는 난간과 케이블의 계단 현상과 떨림을 줄인다"), 0, [S] { return S->GetAntiAliasingQuality(); }, [S](int32 V) { S->SetAntiAliasingQuality(V); });
		Flag(TEXT("볼류메트릭 안개"), TEXT("공기 중에 보이는 빛줄기"), &UBWSettings::bVolumetricFog);
		Add(TEXT("수직 동기화"), TEXT("화면이 가로로 갈라지는 것을 막는다"), [S] { return S->IsVSyncEnabled() ? T_("켬") : T_("끔"); }, [this, S](int32) { S->SetVSyncEnabled(!S->IsVSyncEnabled()); Changed(); });
		Add(TEXT("프레임 제한"), TEXT("초당 화면 수의 상한"), [S] { const int32 F = FMath::RoundToInt(S->GetFrameRateLimit()); return F ? FText::FromString(FString::Printf(TEXT("%d"), F)) : T_("없음"); },
			[this, S](int32 D) { static const float L[] = { 0, 30, 60, 90, 120, 144 }; int32 i = 0; for (int32 k = 0; k < 6; ++k) if (FMath::IsNearlyEqual(L[k], S->GetFrameRateLimit(), 1)) i = k; S->SetFrameRateLimit(L[(i + D + 6) % 6]); Changed(); });
		Slide(TEXT("밝기"), TEXT("가장 어두운 곳의 모양이 겨우 보일 정도가 알맞다"), &UBWSettings::Brightness, .7f, 1.4f, .05f, TEXT("%"), 100);
		Flag(TEXT("모션 블러"), TEXT("빠르게 움직일 때의 잔상"), &UBWSettings::bMotionBlur);
		Flag(TEXT("필름 그레인"), TEXT("화면의 고운 입자"), &UBWSettings::bFilmGrain);
	}
	else if (TabAt == 1)
	{
		Slide(TEXT("전체 음량"), TEXT("게임의 모든 소리"), &UBWSettings::Volume, 0, 1, .05f, TEXT("%"), 100);
		Flag(TEXT("다른 창을 쓸 때 음소거"), TEXT("게임 창이 뒤에 있으면 소리를 끈다"), &UBWSettings::bMuteInBackground);
	}
	else if (TabAt == 2)
	{
		Slide(TEXT("마우스 감도"), TEXT("시점이 도는 빠르기"), &UBWSettings::MouseSpeed, .2f, 3, .1f, TEXT("%"), 100);
		Slide(TEXT("게임패드 감도"), TEXT("오른쪽 스틱으로 시점이 도는 빠르기"), &UBWSettings::PadSpeed, .2f, 3, .1f, TEXT("%"), 100);
		Flag(TEXT("상하 시점 반전"), TEXT("위로 밀면 아래를 본다"), &UBWSettings::bInvertY);
		Add(TEXT("달리기 방식"), TEXT("누르는 동안만 달릴지, 한 번 눌러 켜고 끌지 정한다"), [S] { return S->bToggleRun ? T_("눌러서 전환") : T_("누르는 동안"); }, [this, S](int32) { S->bToggleRun = !S->bToggleRun; Changed(); });
		Slide(TEXT("시야각"), TEXT("1인칭에서 한 번에 보이는 넓이"), &UBWSettings::FieldOfView, 70, 100, 1, TEXT("°"), 1);
		Flag(TEXT("걸을 때 화면 흔들림"), TEXT("어지러우면 끈다"), &UBWSettings::bHeadBob);
	}
	else
	{
		Flag(TEXT("조작키 안내"), TEXT("화면 아래에 모든 조작키를 보여 준다. 게임 중에는 H로 켜고 끈다"), &UBWSettings::bShowKeys);
		Flag(TEXT("목표 표시"), TEXT("왼쪽 위에 지금 할 일을 보여 준다"), &UBWSettings::bShowObjective);
		Flag(TEXT("조준점"), TEXT("화면 가운데의 점"), &UBWSettings::bShowCrosshair);
		Add(TEXT("글자 크기"), TEXT("목표, 대사, 문서의 글자 크기"), [S] { static const TCHAR* N[] = { TEXT("작게"), TEXT("보통"), TEXT("크게") }; return FText::FromString(N[FMath::Clamp(S->TextSize, 0, 2)]); }, [this, S](int32 D) { S->TextSize = (S->TextSize + D + 3) % 3; Changed(); });
		Flag(TEXT("프레임 표시"), TEXT("오른쪽 위에 초당 화면 수와 한 장을 그리는 시간을 보여 준다"), &UBWSettings::bShowFrameRate);
	}
	Add(TEXT("기본값으로"), TEXT("모든 설정을 처음 상태로 되돌린다. 화면 모드와 해상도는 그대로 둔다"), nullptr, nullptr).Go = [this, S]
	{
		Ask(T_("모든 설정을 기본값으로 되돌리시겠습니까?"), [this, S]
		{
			const FIntPoint R = S->GetScreenResolution(); const EWindowMode::Type M = S->GetFullscreenMode();
			S->SetToDefaults();
			S->SetScreenResolution(R); S->SetFullscreenMode(M);
			S->ConfirmVideoMode();
			Changed();
		});
	};
}

void SBWMenu::Changed()
{
	if (UBWSettings* S = UBWSettings::Get()) S->ApplyNonResolutionSettings();
	if (OnApplied) OnApplied();
}

TSharedRef<SWidget> SBWMenu::RowWidget(int32 i, float Size, bool bOption)
{
	static const FSlateColorBrush White(FLinearColor::White);
	const auto Lit = [this, i] { return Rows.IsValidIndex(i) ? Rows[i].Lit : 0.f; };
	TSharedRef<SHorizontalBox> Line = SNew(SHorizontalBox)
	+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Fill)
	[
		SNew(SBox).WidthOverride(3)[ SNew(SImage).Image(&White).ColorAndOpacity_Lambda([=] { return FSlateColor(BWStyle::Amber.CopyWithNewOpacity(Lit())); }) ]
	]
	+ SHorizontalBox::Slot().AutoWidth()[ SNew(SBox).WidthOverride_Lambda([=] { return FOptionalSize(14 + (bOption ? 4 : 10) * Lit()); }) ]
	+ SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
	[
		SNew(STextBlock).Font(BWStyle::Font(bOption ? TEXT("Regular") : TEXT("Light"), Size)).Text(Rows[i].Label)
		.ColorAndOpacity_Lambda([=] { return FSlateColor(FMath::Lerp(BWStyle::Dim * 1.25f, FLinearColor(1, .97f, .9f, 1), Lit()).CopyWithNewOpacity(1)); })
	];
	if (Rows[i].Fill)
	{
		Line->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 16, 0)
		[
			SNew(SBox).WidthOverride(150).HeightOverride(3)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(TAttribute<float>::CreateLambda([this, i] { return Rows.IsValidIndex(i) && Rows[i].Fill ? FMath::Max(.001f, Rows[i].Fill()) : .001f; }))[ SNew(SImage).Image(&White).ColorAndOpacity_Lambda([=] { return FSlateColor(FMath::Lerp(BWStyle::Dim, BWStyle::Amber, Lit())); }) ]
				+ SHorizontalBox::Slot().FillWidth(TAttribute<float>::CreateLambda([this, i] { return Rows.IsValidIndex(i) && Rows[i].Fill ? FMath::Max(.001f, 1 - Rows[i].Fill()) : 1.f; }))[ SNew(SImage).Image(&White).ColorAndOpacity(FLinearColor(1, 1, 1, .12f)) ]
			]
		];
	}
	if (Rows[i].Value)
	{
		auto Arrow = [&](const TCHAR* Glyph) { return SNew(STextBlock).Font(BWStyle::Font(TEXT("Regular"), Size * .8f)).Text(FText::FromString(Glyph)).ColorAndOpacity_Lambda([=] { return FSlateColor(BWStyle::Amber.CopyWithNewOpacity(Lit())); }); };
		Line->AddSlot().AutoWidth().VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(Rows[i].Fill ? 104 : 270)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ Arrow(TEXT("‹")) ]
				+ SHorizontalBox::Slot().FillWidth(1).HAlign(HAlign_Center).VAlign(VAlign_Center)
				[
					SNew(STextBlock).Font(BWStyle::Font(TEXT("Bold"), Size * .92f)).Text_Lambda([this, i] { return Rows.IsValidIndex(i) && Rows[i].Value ? Rows[i].Value() : FText::GetEmpty(); })
					.ColorAndOpacity_Lambda([=] { return FSlateColor(FMath::Lerp(BWStyle::Ink * .8f, FLinearColor(1, .97f, .9f, 1), Lit()).CopyWithNewOpacity(1)); })
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ Arrow(TEXT("›")) ]
			]
		];
	}
	TSharedRef<SWidget> W = SNew(SBorder).BorderImage(&White).Padding(FMargin(0, bOption ? 3.5f : 6.f, 14, bOption ? 3.5f : 6.f))
		.BorderBackgroundColor_Lambda([=] { return FSlateColor(FLinearColor(1, .62f, .3f, (bOption ? .055f : .0f) * Lit())); })[ Line ];
	Rows[i].Widget = W;
	return W;
}

TSharedRef<SWidget> SBWMenu::Legend()
{
	TSharedRef<SHorizontalBox> L = SNew(SHorizontalBox);
	auto Item = [&](const TCHAR* Key, const TCHAR* Pad, const TCHAR* Label)
	{
		L->AddSlot().AutoWidth().VAlign(VAlign_Center)
		[
			SNew(SWidgetSwitcher).WidgetIndex_Lambda([] { return FBWDevice::bPad ? 1 : 0; })
			+ SWidgetSwitcher::Slot()[ BWStyle::Cap(FText::FromString(Key), 11) ]
			+ SWidgetSwitcher::Slot()[ BWStyle::Cap(FText::FromString(Pad), 11) ]
		];
		L->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(9, 0, 30, 0)[ SNew(STextBlock).Font(BWStyle::Font(TEXT("Regular"), 12)).ColorAndOpacity(BWStyle::Ink * .8f).Text(FText::FromString(Label)) ];
	};
	if (Rows.Num()) { Item(TEXT("↑ ↓"), TEXT("십자 ↑↓"), TEXT("이동")); if (Now != EBWPage::Settings) Item(TEXT("Enter"), TEXT("A"), TEXT("선택")); }
	if (Now == EBWPage::Settings) { Item(TEXT("← →"), TEXT("십자 ←→"), TEXT("바꾸기")); Item(TEXT("Q  E"), TEXT("LB  RB"), TEXT("항목 묶음")); }
	if (Stack.Num() || Now == EBWPage::Pause) Item(TEXT("Esc"), TEXT("B"), Now == EBWPage::Pause ? TEXT("계속하기") : TEXT("뒤로"));
	return L;
}

TSharedRef<SWidget> SBWMenu::ControlsPage()
{
	TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
	auto Line = [&](TSharedRef<SWidget> A, TSharedRef<SWidget> K, TSharedRef<SWidget> P, TSharedRef<SWidget> H, float Gap)
	{
		B->AddSlot().AutoHeight().Padding(0, Gap)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ SNew(SBox).WidthOverride(170)[ A ] ]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ SNew(SBox).WidthOverride(230).HAlign(HAlign_Left)[ K ] ]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ SNew(SBox).WidthOverride(170).HAlign(HAlign_Left)[ P ] ]
			+ SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[ H ]
		];
	};
	auto Head = [](const TCHAR* T) { return SNew(STextBlock).Font(BWStyle::Font(TEXT("Bold"), 12)).ColorAndOpacity(BWStyle::Amber).Text(FText::FromString(T)); };
	Line(Head(TEXT("동작")), Head(TEXT("키보드·마우스")), Head(TEXT("게임패드")), Head(TEXT("설명")), 10);
	const TArray<FBWControl>& C = UBWSettings::Controls();
	for (int32 i = 0; i < C.Num(); ++i)
		Line(SNew(STextBlock).Font(BWStyle::Font(TEXT("Regular"), 16)).ColorAndOpacity(BWStyle::Ink).Text(FText::FromString(C[i].Label)), BWStyle::Caps(i, 13, 0), BWStyle::Caps(i, 13, 1),
			SNew(STextBlock).Font(BWStyle::Font(TEXT("Regular"), 13)).ColorAndOpacity(BWStyle::Dim * 1.25f).AutoWrapText(true).Text(FText::FromString(C[i].Hint)), 8.5f);
	return B;
}

void SBWMenu::Rebuild()
{
	const float Keep = Rows.IsValidIndex(At) ? Rows[At].Lit : 0;
	FillRows();
	if (Rows.Num()) { At = FMath::Clamp(At, 0, Rows.Num() - 1); Rows[At].Lit = Keep; }
	PageAge = 0;
	SetVisibility(Now == EBWPage::None ? EVisibility::Collapsed : EVisibility::Visible);
	if (Now == EBWPage::None) { Body->SetContent(SNullWidget::NullWidget); return; }

	auto Text = [](const FText& T, const FSlateFontInfo& F, const FLinearColor& C) { return SNew(STextBlock).Font(F).ColorAndOpacity(C).Text(T); };
	auto Wordmark = [&](float S)
	{
		static const FSlateColorBrush White(FLinearColor::White);
		return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()[ Text(T_("NB-7"), BWStyle::Mark(118 * S, 60), FLinearColor(.93f, .94f, .90f, 1)) ]
		+ SVerticalBox::Slot().AutoHeight().Padding(8 * S, -6 * S, 0, 0)[ Text(T_("BRINEWORKS"), BWStyle::Mark(31 * S, 640), FLinearColor(.93f, .94f, .90f, 1)) ]
		+ SVerticalBox::Slot().AutoHeight().Padding(8 * S, 20 * S, 0, 0).HAlign(HAlign_Left)[ SNew(SBox).WidthOverride(74 * S).HeightOverride(2)[ SNew(SImage).Image(&White).ColorAndOpacity(BWStyle::Amber) ] ]
		+ SVerticalBox::Slot().AutoHeight().Padding(8 * S, 16 * S, 0, 0)[ Text(T_("엔셀라두스 해저 염수 추출 시설"), BWStyle::Font(TEXT("Regular"), 15 * S, 60), BWStyle::Ink * .82f) ];
	};
	auto List = [&](float Size, bool bOption)
	{
		TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
		for (int32 i = 0; i < Rows.Num(); ++i) B->AddSlot().AutoHeight().Padding(0, Rows[i].Go && bOption ? 8 : 0, 0, 0)[ RowWidget(i, Size, bOption) ];
		return B;
	};
	auto HintLine = SNew(STextBlock).Font(BWStyle::Font(TEXT("Regular"), 13)).ColorAndOpacity(BWStyle::Ink * .75f).WrapTextAt(760).Text_Lambda([this] { return Rows.IsValidIndex(At) ? Rows[At].Hint : FText::GetEmpty(); });
	TSharedRef<SOverlay> O = SNew(SOverlay);

	if (Now == EBWPage::Title)
	{
		O->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(130, 0, 0, 90)[ Wordmark(1.12f) ];
		O->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(140, 0, 0, 120)
		[
			SNew(STextBlock).Font(BWStyle::Font(TEXT("Regular"), 17, 40)).Text(T_("아무 키나 누르십시오"))
			.ColorAndOpacity_Lambda([] { return FSlateColor(BWStyle::Ink.CopyWithNewOpacity(.35f + .55f * (.5f + .5f * FMath::Sin(float(FPlatformTime::Seconds()) * 2.2f)))); })
		];
	}
	else if (Now == EBWPage::Main)
	{
		O->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(130, 150, 0, 0)[ Wordmark(.86f) ];
		O->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(134, 0, 0, 190)[ SNew(SBox).WidthOverride(420)[ List(25, false) ] ];
		O->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(140, 0, 0, 138)[ HintLine ];
	}
	else if (Now == EBWPage::Pause)
	{
		O->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(134, 0, 0, 40)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().Padding(6, 0, 0, 34)[ Text(T_("일시정지"), BWStyle::Font(TEXT("Light"), 44, 20), BWStyle::Ink) ]
			+ SVerticalBox::Slot().AutoHeight()[ SNew(SBox).WidthOverride(420)[ List(24, false) ] ]
			+ SVerticalBox::Slot().AutoHeight().Padding(6, 26, 0, 0)[ HintLine ]
		];
	}
	else if (Now == EBWPage::Settings)
	{
		static const TCHAR* Names[] = { TEXT("그래픽"), TEXT("소리"), TEXT("조작"), TEXT("화면 표시") };
		TSharedRef<SHorizontalBox> Tabs = SNew(SHorizontalBox);
		static const FSlateColorBrush White(FLinearColor::White);
		for (int32 i = 0; i < 4; ++i)
			Tabs->AddSlot().AutoWidth().Padding(0, 0, 38, 0)
			[
				SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("NoBorder")).Padding(0).OnMouseButtonDown_Lambda([this, i](const FGeometry&, const FPointerEvent&) { SetTab(i); return FReply::Handled(); })
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()[ Text(FText::FromString(Names[i]), BWStyle::Font(i == TabAt ? TEXT("Bold") : TEXT("Regular"), 18), i == TabAt ? BWStyle::Ink : BWStyle::Dim) ]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)[ SNew(SBox).HeightOverride(2)[ SNew(SImage).Image(&White).ColorAndOpacity(i == TabAt ? BWStyle::Amber : FLinearColor(1, 1, 1, .10f)) ] ]
				]
			];
		O->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Fill).Padding(130, 62, 0, 86)
		[
			SNew(SBox).WidthOverride(790)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[ Text(T_("설정"), BWStyle::Font(TEXT("Light"), 36, 20), BWStyle::Ink) ]
				+ SVerticalBox::Slot().AutoHeight().Padding(2, 18, 0, 16)[ Tabs ]
				+ SVerticalBox::Slot().AutoHeight()[ List(15.5f, true) ]
				+ SVerticalBox::Slot().AutoHeight().Padding(16, 16, 0, 0)[ HintLine ]
			]
		];
		if (TabAt == 0) O->AddSlot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(0, 0, 60, 40)
		[
			SNew(STextBlock).Font(BWStyle::Font(TEXT("Regular"), 12)).ColorAndOpacity(BWStyle::Ink * .8f).Justification(ETextJustify::Right).LineHeightPercentage(1.3f)
			.ShadowOffset(FVector2D(1, 1)).ShadowColorAndOpacity(FLinearColor(0, 0, 0, .8f)).Text_Lambda([this]
			{
				const UBWSettings* S = UBWSettings::Get();
				const FVector2D V = GetTickSpaceGeometry().GetAbsoluteSize();
				const float K = S ? S->RenderScale / 100 : 1;
				return FText::FromString(FString::Printf(TEXT("%s\n%d × %d로 그려 %d × %d로 출력\n%.0f fps"), *GRHIAdapterName, FMath::RoundToInt32(V.X * K), FMath::RoundToInt32(V.Y * K), FMath::RoundToInt32(V.X), FMath::RoundToInt32(V.Y), Hud ? 1000.f / FMath::Max(.1f, Hud->FrameTime()) : 0.f));
			})
		];
	}
	else if (Now == EBWPage::Controls)
	{
		O->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(130, 0, 0, 40)
		[
			SNew(SBox).WidthOverride(1120)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 22)[ Text(T_("조작키"), BWStyle::Font(TEXT("Light"), 40, 20), BWStyle::Ink) ]
				+ SVerticalBox::Slot().AutoHeight()[ ControlsPage() ]
			]
		];
	}
	else if (Now == EBWPage::Confirm)
	{
		O->AddSlot().HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(620)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 30)
				[
					SNew(STextBlock).Font(BWStyle::Font(TEXT("Light"), 24)).ColorAndOpacity(BWStyle::Ink).Justification(ETextJustify::Center).AutoWrapText(true).LineHeightPercentage(1.25f)
					.Text_Lambda([this] { return Deadline > 0 ? FText::FromString(FString::Printf(TEXT("%s\n%d초 뒤에 되돌립니다"), *Question.ToString(), FMath::Max(0, FMath::CeilToInt(float(Deadline - FPlatformTime::Seconds()))))) : Question; })
				]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ SNew(SBox).WidthOverride(200)[ List(21, false) ] ]
			]
		];
	}
	else if (Now == EBWPage::Ending)
	{
		O->AddSlot().HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ Text(T_("외부 해치가 열린다."), BWStyle::Font(TEXT("Light"), 30), BWStyle::Ink) ]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 14, 0, 70)[ Text(T_("NB-7의 유정은 아직 돌고 있다."), BWStyle::Font(TEXT("Light"), 21), BWStyle::Ink * .75f) ]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ SNew(SBox).WidthOverride(220)[ List(20, false) ] ]
		];
	}
	if (Now != EBWPage::Title) O->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(134, 0, 0, 40)[ Legend() ];
	Body->SetContent(O);
}

// ---------------------------------------------------------------- input
void SBWMenu::Select(int32 i, bool bSound)
{
	if (!Rows.Num()) return;
	i = (i + Rows.Num()) % Rows.Num();
	if (i == At) return;
	At = i;
	if (bSound) Sound(TEXT("S_UI"), .35f);
}

void SBWMenu::Activate(int32 i)
{
	if (!Rows.IsValidIndex(i)) return;
	if (Rows[i].Go) { Sound(TEXT("S_LampClick"), .8f); const TFunction<void()> F = Rows[i].Go; F(); }
	else StepRow(i, 1);
}

void SBWMenu::StepRow(int32 i, int32 Dir)
{
	if (!Rows.IsValidIndex(i) || !Rows[i].Step) return;
	Sound(TEXT("S_UI"), .6f);
	const TFunction<void(int32)> F = Rows[i].Step;
	F(Dir);
}

FReply SBWMenu::OnKeyDown(const FGeometry&, const FKeyEvent& E)
{
	const FKey K = E.GetKey();
	if (Hud && Hud->IsLeaving()) return FReply::Handled();
	if (Now == EBWPage::Title) { Sound(TEXT("S_LampClick"), .8f); Open(EBWPage::Main); return FReply::Handled(); }
	if (K == EKeys::Up || K == EKeys::W || K == EKeys::Gamepad_DPad_Up || K == EKeys::Gamepad_LeftStick_Up) Select(At - 1);
	else if (K == EKeys::Down || K == EKeys::S || K == EKeys::Gamepad_DPad_Down || K == EKeys::Gamepad_LeftStick_Down) Select(At + 1);
	else if (K == EKeys::Left || K == EKeys::A || K == EKeys::Gamepad_DPad_Left || K == EKeys::Gamepad_LeftStick_Left) StepRow(At, -1);
	else if (K == EKeys::Right || K == EKeys::D || K == EKeys::Gamepad_DPad_Right || K == EKeys::Gamepad_LeftStick_Right) StepRow(At, 1);
	else if (E.IsRepeat()) return FReply::Handled();
	else if (Now == EBWPage::Settings && (K == EKeys::Q || K == EKeys::Gamepad_LeftShoulder)) SetTab(TabAt - 1);
	else if (Now == EBWPage::Settings && (K == EKeys::E || K == EKeys::Tab || K == EKeys::Gamepad_RightShoulder)) SetTab(TabAt + 1);
	else if (K == EKeys::Enter || K == EKeys::SpaceBar || K == EKeys::E || K == EKeys::Gamepad_FaceButton_Bottom) Activate(At);
	else if (K == EKeys::Escape || K == EKeys::BackSpace || K == EKeys::Gamepad_FaceButton_Right || K == EKeys::Gamepad_Special_Right) Back();
	else return FReply::Unhandled();
	return FReply::Handled();
}

FReply SBWMenu::OnMouseButtonDown(const FGeometry&, const FPointerEvent& E)
{
	if (Hud && Hud->IsLeaving()) return FReply::Handled();
	if (Now == EBWPage::Title) { Sound(TEXT("S_LampClick"), .8f); Open(EBWPage::Main); return FReply::Handled(); }
	if (E.GetEffectingButton() == EKeys::RightMouseButton) { Back(); return FReply::Handled(); }
	for (int32 i = 0; i < Rows.Num(); ++i)
	{
		if (!Rows[i].Widget || !Rows[i].Widget->GetTickSpaceGeometry().IsUnderLocation(E.GetScreenSpacePosition())) continue;
		At = i;
		const FVector2D P = Rows[i].Widget->GetTickSpaceGeometry().AbsoluteToLocal(E.GetScreenSpacePosition());
		const float W = Rows[i].Widget->GetTickSpaceGeometry().GetLocalSize().X;
		// the value field: left half goes back, right half goes on
		if (Rows[i].Step) StepRow(i, P.X > W - (Rows[i].Fill ? 280 : 290) && P.X < W - (Rows[i].Fill ? 66 : 149) ? -1 : 1); else Activate(i);
		break;
	}
	return FReply::Handled().SetUserFocus(SharedThis(this), EFocusCause::Mouse);
}

FReply SBWMenu::OnMouseWheel(const FGeometry&, const FPointerEvent& E)
{
	Select(At + (E.GetWheelDelta() > 0 ? -1 : 1));
	return FReply::Handled();
}

// ---------------------------------------------------------------- drawing
void SBWMenu::Tick(const FGeometry& G, const double Time, const float Dt)
{
	SCompoundWidget::Tick(G, Time, Dt);
	PageAge += Dt;
	const FVector2D Mouse = FSlateApplication::Get().GetCursorPos(), Last = FSlateApplication::Get().GetLastCursorPos();
	for (int32 i = 0; i < Rows.Num(); ++i)
	{
		if (!FBWDevice::bPad && Mouse != Last && Rows[i].Widget && Rows[i].Widget->GetTickSpaceGeometry().IsUnderLocation(Mouse)) Select(i);
		Rows[i].Lit = FMath::FInterpTo(Rows[i].Lit, i == At ? 1.f : 0.f, FMath::Min(Dt, .05f), 16.f);
	}
	Body->SetRenderOpacity(FMath::Clamp(PageAge / .22f, 0.f, 1.f));
	if (Now == EBWPage::Confirm && Deadline > 0 && FPlatformTime::Seconds() > Deadline) Back();
}

int32 SBWMenu::OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Cull, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
	const FVector2D S = G.GetLocalSize();
	static const FSlateColorBrush White(FLinearColor::White);
	if (Now == EBWPage::Ending || Now == EBWPage::Confirm || Now == EBWPage::Controls)
		FSlateDrawElement::MakeBox(Out, Layer, G.ToPaintGeometry(), &White, ESlateDrawEffect::None, FLinearColor(.003f, .004f, .004f, Now == EBWPage::Ending ? .985f : .84f));
	else
	{
		// darker on the side of the text, the live picture stays clean on the other side
		const float D = Now == EBWPage::Settings ? .93f : Now == EBWPage::Pause ? .88f : .80f, Edge = Now == EBWPage::Settings ? .50f : .30f;
		TArray<FSlateGradientStop> Stops;
		Stops.Add(FSlateGradientStop(FVector2D(0, 0), FLinearColor(.003f, .004f, .004f, D)));
		Stops.Add(FSlateGradientStop(FVector2D(S.X * Edge, 0), FLinearColor(.003f, .004f, .004f, D * .9f)));
		Stops.Add(FSlateGradientStop(FVector2D(S.X * (Edge + .22f), 0), FLinearColor(.003f, .004f, .004f, Now == EBWPage::Pause ? .42f : .12f)));
		Stops.Add(FSlateGradientStop(FVector2D(S.X, 0), FLinearColor(.003f, .004f, .004f, Now == EBWPage::Pause ? .30f : 0)));
		FSlateDrawElement::MakeGradient(Out, Layer, G.ToPaintGeometry(), Stops, Orient_Vertical);
	}
	return SCompoundWidget::OnPaint(Args, G, Cull, Out, Layer + 1, Style, bEnabled);
}
