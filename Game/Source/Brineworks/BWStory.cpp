#include "BWStory.h"
#include "Engine/World.h"

const FName UBWStory::MainPower(TEXT("MainPower"));
const FName UBWStory::SteamOff(TEXT("SteamOff"));
const FName UBWStory::GateOpen(TEXT("GateOpen"));
const FName UBWStory::Escaped(TEXT("Escaped"));

UBWStory* UBWStory::Get(const UObject* Context)
{
	const UWorld* World = Context ? Context->GetWorld() : nullptr;
	return World ? World->GetSubsystem<UBWStory>() : nullptr;
}

bool UBWStory::Fire(FName Event)
{
	if (Event.IsNone() || Fired.Contains(Event)) return false;
	Fired.Add(Event);
	Order.Add(Event);
	UE_LOG(LogTemp, Display, TEXT("BW event %s"), *Event.ToString());
	OnEvent.Broadcast(Event);
	return true;
}

bool UBWStory::HasAll(const TArray<FName>& Events) const
{
	for (const FName& E : Events) if (!Has(E)) return false;
	return true;
}

void UBWStory::Say(const FText& Text, float Seconds)
{
	Line = Text;
	LineEnd = GetWorld()->GetTimeSeconds() + Seconds;
}

FText UBWStory::Message() const
{
	return GetWorld()->GetTimeSeconds() < LineEnd ? Line : FText::GetEmpty();
}

FText UBWStory::Objective() const
{
	if (Has(Escaped)) return FText::FromString(TEXT("로크 가동 완료"));
	if (Has(GateOpen)) return FText::FromString(TEXT("승무원 로크로 돌아가 외부 해치를 가동하라"));
	if (Has(MainPower)) return FText::FromString(TEXT("분석실을 지나 승무원 로크로 돌아가라"));
	if (Has(SteamOff)) return FText::FromString(TEXT("분리 홀을 올라 제어실에서 주 모선 MB-1을 복구하라"));
	if (Has(TEXT("Collapse"))) return FText::FromString(TEXT("통로가 막혔다. 펌프 갤러리로 우회하라"));
	return FText::FromString(TEXT("로크에 전원이 없다. 제어실로 가는 길을 찾아라"));
}
