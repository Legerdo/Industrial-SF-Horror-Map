#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BWTestRunner.generated.h"

/** Plays the level from a JSON route using the same movement and use code as the player.
 *  -BWRoute=<file.json> -BWOut=<folder>. Writes report.json, frames.csv and screenshots, then quits. */
UCLASS()
class BRINEWORKS_API ABWTestRunner : public AActor
{
	GENERATED_BODY()
public:
	ABWTestRunner();
	void Load(const FString& File);
	virtual void Tick(float Dt) override;
private:
	struct FStep { FString Op, Name; FVector P = FVector::ZeroVector; float Value = 0, Pitch = 0; bool bFlag = false; };
	void Next(bool bOk, const FString& Why = FString());
	void Finish();
	void Begin();
	TArray<FStep> Steps;
	TArray<FString> Log;
	struct FSample { float Ms, Game, Render, Gpu; FString Zone; FVector P; };
	TArray<FSample> Samples;
	int32 At = -1, Failures = 0, Settle = 0;
	float Clock = 0, StuckFor = 0, BestDist = 0;
	FString Out, Zone;
	bool bPerf = false, bQuitOnFail = false, bKeyToMenu = false;
	FRotator AimBefore = FRotator::ZeroRotator;
};
