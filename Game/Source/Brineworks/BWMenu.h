#pragma once
#include "CoreMinimal.h"
#include "Framework/Application/IInputProcessor.h"
#include "InputCoreTypes.h"
#include "Fonts/SlateFontInfo.h"
#include "Widgets/SCompoundWidget.h"

class ABWHud;
class SBox;

enum class EBWPage : uint8 { None, Title, Main, Pause, Settings, Controls, Confirm, Ending };

/** Shared look of the menus and the in-game overlay. */
namespace BWStyle
{
	FSlateFontInfo Font(const TCHAR* Weight, float Size, int32 Spacing = 0);   // Weight: Light, Regular, Bold
	FSlateFontInfo Mark(float Size, int32 Spacing);                            // Latin wordmark
	TSharedRef<SWidget> Cap(const FText& Text, float Size = 11);
	/** Key caps of one line of the control table; follows the device that was used last unless Fixed is 0 (keyboard) or 1 (gamepad). */
	TSharedRef<SWidget> Caps(int32 Control, float Size = 11, int32 Fixed = -1);
	int32 ControlIndex(FName Action);
	const FLinearColor Ink(.86f, .88f, .84f, 1), Dim(.50f, .54f, .51f, 1), Amber(1.f, .50f, .13f, 1);
}

/** Remembers whether the last input came from a gamepad. */
class FBWDevice : public IInputProcessor
{
public:
	static bool bPad;
	virtual void Tick(const float, FSlateApplication&, TSharedRef<ICursor>) override {}
	virtual bool HandleKeyDownEvent(FSlateApplication&, const FKeyEvent& E) override { bPad = E.GetKey().IsGamepadKey(); return false; }
	virtual bool HandleAnalogInputEvent(FSlateApplication&, const FAnalogInputEvent& E) override { if (E.GetKey().IsGamepadKey() && FMath::Abs(E.GetAnalogValue()) > .35f) bPad = true; return false; }
	virtual bool HandleMouseMoveEvent(FSlateApplication&, const FPointerEvent& E) override { if (E.GetCursorDelta().SizeSquared() > 4) bPad = false; return false; }
	virtual bool HandleMouseButtonDownEvent(FSlateApplication&, const FPointerEvent&) override { bPad = false; return false; }
};

/** Title, main, pause, settings, controls and ending pages. Works with mouse, keyboard and gamepad. */
class SBWMenu : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SBWMenu) {}
	SLATE_END_ARGS()
	void Construct(const FArguments&, ABWHud* InHud);

	void Open(EBWPage P);                    // clears the history
	void Push(EBWPage P);
	void Back();
	EBWPage Page() const { return Now; }
	int32 Tab() const { return TabAt; }
	void SetTab(int32 T);
	int32 RowCount() const { return Rows.Num(); }
	FString RowName(int32 i) const { return Rows.IsValidIndex(i) ? Rows[i].Label.ToString() : FString(); }
	int32 Selected() const { return At; }
	/** Called after a value was changed and applied. */
	TFunction<void()> OnApplied;

	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& G, const FKeyEvent& E) override;
	virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseWheel(const FGeometry& G, const FPointerEvent& E) override;
	virtual void Tick(const FGeometry& G, const double Now, const float Dt) override;
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Cull, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;

private:
	struct FRow
	{
		FText Label, Hint;
		TFunction<void()> Go;
		TFunction<FText()> Value;
		TFunction<void(int32)> Step;
		TFunction<float()> Fill;
		float Lit = 0;
		TSharedPtr<SWidget> Widget;
	};
	void Rebuild();
	void FillRows();
	void FillSettings();
	void Ask(const FText& Question, TFunction<void()> Yes, TFunction<void()> No = nullptr, float Seconds = 0);
	void Select(int32 i, bool bSound = true);
	void Activate(int32 i);
	void StepRow(int32 i, int32 Dir);
	void Changed();
	void Sound(const TCHAR* Name, float Volume = 1);
	TSharedRef<SWidget> RowWidget(int32 i, float Size, bool bOption);
	TSharedRef<SWidget> Legend();
	TSharedRef<SWidget> ControlsPage();

	ABWHud* Hud = nullptr;
	TSharedPtr<SBox> Body;
	EBWPage Now = EBWPage::None;
	TArray<EBWPage> Stack;
	TArray<int32> StackAt;
	TArray<FRow> Rows;
	int32 At = 0, TabAt = 0;
	FText Question;
	TFunction<void()> Yes, No;
	double Deadline = 0;
	float PageAge = 0;
	bool bDirtyDisplay = false;
};
