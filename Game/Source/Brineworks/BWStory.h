#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "BWStory.generated.h"

DECLARE_MULTICAST_DELEGATE_OneParam(FBWEventSignature, FName);

/** Facility state. Named events are fired once and remembered; doors, lights, steam and sound listen to them. */
UCLASS()
class BRINEWORKS_API UBWStory : public UWorldSubsystem
{
	GENERATED_BODY()
public:
	/** Fires an event; returns false when it had already happened. */
	bool Fire(FName Event);
	bool Has(FName Event) const { return Event.IsNone() || Fired.Contains(Event); }
	bool HasAll(const TArray<FName>& Events) const;
	const TArray<FName>& History() const { return Order; }

	void Say(const FText& Text, float Seconds = 5.f);
	FText Message() const;
	FText Objective() const;

	FBWEventSignature OnEvent;

	static const FName MainPower;
	static const FName SteamOff;
	static const FName GateOpen;
	static const FName Escaped;
	static UBWStory* Get(const UObject* Context);

private:
	TSet<FName> Fired;
	TArray<FName> Order;
	FText Line;
	double LineEnd = 0;
};
