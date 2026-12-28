#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "BWGame.generated.h"

UCLASS()
class BRINEWORKS_API ABWGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	ABWGameMode();
	virtual void StartPlay() override;
};

enum class EBWPage : uint8;
class ACameraActor;

/** Title sequence, menus and the in-game overlay (objective, prompt, subtitles, reader, key strip). */
UCLASS()
class BRINEWORKS_API ABWHud : public AHUD
{
	GENERATED_BODY()
public:
	ABWHud();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float Dt) override;

	void ShowTitle();
	void StartGame();
	void OpenPause();
	void CloseMenu();
	/** Loads the level again: straight into the game or to the title. */
	void Restart(bool bToTitle);
	void Quit();
	bool InTitle() const { return bTitle; }
	/** A fade to black is running that ends in the game, a restart or the desktop. */
	bool IsLeaving() const { return Then != nullptr; }
	float FrameTime() const { return FrameMs; }
	EBWPage MenuPage() const;
	class SBWMenu* GetMenu() const { return Menu.Get(); }

	/** Hidden for clean captures. */
	static bool bHideAll;
private:
	void MenuInput(bool bOn);
	void TitleCamera(float Dt);
	TSharedPtr<class SWidget> Overlay;
	TSharedPtr<class SBWMenu> Menu;
	TSharedPtr<class SImage> Curtain;
	TSharedPtr<class FBWDevice> Device;
	UPROPERTY() TObjectPtr<ACameraActor> Camera;
	bool bTitle = false, bEnded = false;
	int32 Shot = -1;
	float ShotTime = 0, EndClock = 0, FrameMs = 16;
	double ClosedAt = 0;
	float Shade = 1, ShadeRate = .8f;      // black over everything
	TFunction<void()> Then;                // what happens once it is black
	static bool bSkipTitle;
};
