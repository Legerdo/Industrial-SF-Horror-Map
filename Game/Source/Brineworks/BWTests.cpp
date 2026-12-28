#include "BWCharacter.h"
#include "BWInteract.h"
#include "BWSettings.h"
#include "HAL/FileManager.h"
#include "Engine/Engine.h"
#include "BWStory.h"
#include "BWWorld.h"
#include "Animation/AnimBlueprintGeneratedClass.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerStart.h"
#include "HAL/IConsoleManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Tests/AutomationCommon.h"

#if WITH_DEV_AUTOMATION_TESTS

#define BW_TEST(Class, Name) IMPLEMENT_SIMPLE_AUTOMATION_TEST(Class, Name, EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

namespace
{
	/** Play world with the facility state in it. */
	struct FBWWorld : FTestWorldWrapper
	{
		FBWWorld() { CreateTestWorld(EWorldType::Game); BeginPlayInTestWorld(); }
		UBWStory* Story() const { return UBWStory::Get(GetTestWorld()); }
		template <class T> T* Add(TFunctionRef<void(T*)> Setup, const FTransform& At = FTransform::Identity)
		{
			T* A = GetTestWorld()->SpawnActorDeferred<T>(T::StaticClass(), At);
			Setup(A);
			A->FinishSpawning(At);
			return A;
		}
		void Run(float Seconds) { for (float t = 0; t < Seconds; t += .02f) TickTestWorld(.02f); }
	};
}

BW_TEST(FBWSuit, "Brineworks.Character.SuitFitsTheAnimations")
bool FBWSuit::RunTest(const FString&)
{
	FBWWorld W;
	ABWCharacter* C = W.Add<ABWCharacter>([](ABWCharacter*) {});
	const USkeletalMesh* Suit = C->GetMesh()->GetSkeletalMeshAsset();
	if (!TestNotNull("the body has a mesh", Suit)) return false;
	TestEqual("it is the work suit", Suit->GetName(), FString(TEXT("SKM_Suit")));
	const UAnimBlueprintGeneratedClass* Anim = Cast<UAnimBlueprintGeneratedClass>(C->GetMesh()->GetAnimClass());
	if (TestNotNull("it is animated", Anim)) TestTrue("the animations are made for its skeleton", Anim->TargetSkeleton == Suit->GetSkeleton());
	for (const FSkeletalMaterial& M : Suit->GetMaterials()) TestNotNull(*FString::Printf(TEXT("slot %s has a material"), *M.MaterialSlotName.ToString()), M.MaterialInterface.Get());
	TestTrue("the player's body stays out of the first person picture", C->GetMesh()->bOwnerNoSee);
	return true;
}

BW_TEST(FBWStoryOnce, "Brineworks.Story.EventsFireOnce")
bool FBWStoryOnce::RunTest(const FString&)
{
	FBWWorld W;
	UBWStory* S = W.Story();
	if (!TestNotNull(TEXT("story subsystem"), S)) return false;
	int32 Heard = 0;
	S->OnEvent.AddLambda([&](FName) { ++Heard; });
	TestTrue(TEXT("first fire"), S->Fire(UBWStory::MainPower));
	TestFalse(TEXT("second fire is ignored"), S->Fire(UBWStory::MainPower));
	TestFalse(TEXT("empty event is ignored"), S->Fire(NAME_None));
	TestEqual(TEXT("listeners heard it once"), Heard, 1);
	TestTrue(TEXT("no requirement is always met"), S->HasAll({}));
	TestFalse(TEXT("one of two is not enough"), S->HasAll({ UBWStory::MainPower, UBWStory::GateOpen }));
	S->Fire(UBWStory::GateOpen);
	TestTrue(TEXT("both present"), S->HasAll({ UBWStory::MainPower, UBWStory::GateOpen }));
	return true;
}

BW_TEST(FBWObjective, "Brineworks.Story.ObjectiveFollowsProgress")
bool FBWObjective::RunTest(const FString&)
{
	FBWWorld W;
	UBWStory* S = W.Story();
	TSet<FString> Seen;
	Seen.Add(S->Objective().ToString());
	for (FName E : { FName("Collapse"), UBWStory::SteamOff, UBWStory::MainPower, UBWStory::GateOpen, UBWStory::Escaped }) { S->Fire(E); Seen.Add(S->Objective().ToString()); }
	TestEqual(TEXT("every stage shows its own objective"), Seen.Num(), 6);
	return true;
}

BW_TEST(FBWDoorLock, "Brineworks.Interact.DoorNeedsItsEvents")
bool FBWDoorLock::RunTest(const FString&)
{
	FBWWorld W;
	ABWDoor* D = W.Add<ABWDoor>([](ABWDoor* A) { A->Requires = { UBWStory::MainPower }; A->Event = UBWStory::GateOpen; A->Seconds = .5f; A->Travel = 72; });
	const FVector Closed = D->LeafA->GetRelativeLocation();
	TestTrue(TEXT("locked at first"), D->IsLocked());
	TestFalse(TEXT("use is refused"), D->Use(nullptr));
	W.Run(1.f);
	TestTrue(TEXT("leaf did not move"), D->LeafA->GetRelativeLocation().Equals(Closed, .01));
	TestFalse(TEXT("no event from a refused use"), W.Story()->Has(UBWStory::GateOpen));
	W.Story()->Fire(UBWStory::MainPower);
	TestTrue(TEXT("use works with power"), D->Use(nullptr));
	W.Run(1.f);
	TestTrue(TEXT("door is open"), D->IsOpen());
	TestEqual(TEXT("leaf travelled"), D->LeafA->GetRelativeLocation().X, Closed.X - 72.0, .1);
	TestTrue(TEXT("event fired when done"), W.Story()->Has(UBWStory::GateOpen));
	TestFalse(TEXT("an open door cannot be used again"), D->Use(nullptr));
	return true;
}

BW_TEST(FBWLeverTurn, "Brineworks.Interact.LeverFiresWhenTurned")
bool FBWLeverTurn::RunTest(const FString&)
{
	FBWWorld W;
	ABWLever* L = W.Add<ABWLever>([](ABWLever* A) { A->Event = UBWStory::SteamOff; A->Seconds = .6f; });
	TestTrue(TEXT("use starts"), L->Use(nullptr));
	W.Run(.2f);
	TestFalse(TEXT("event waits for the full turn"), W.Story()->Has(UBWStory::SteamOff));
	TestFalse(TEXT("cannot be used twice"), L->Use(nullptr) && L->Use(nullptr));
	W.Run(1.f);
	TestTrue(TEXT("event after the turn"), W.Story()->Has(UBWStory::SteamOff));
	return true;
}

BW_TEST(FBWSteam, "Brineworks.World.SteamBlocksUntilIsolated")
bool FBWSteam::RunTest(const FString&)
{
	FBWWorld W;
	ABWParticles* P = W.Add<ABWParticles>([](ABWParticles* A) { A->OffEvent = UBWStory::SteamOff; A->BlockerExtent = FVector(30, 130, 160); });
	W.Run(.1f);
	TestTrue(TEXT("jet runs"), P->IsEmitting());
	P->SetActorRotation(FRotator(8, 78, 0));
	TestTrue(TEXT("blocker stays in level axes"), P->Blocker->GetComponentRotation().IsNearlyZero(.1));
	ABWParticles* Q = W.Add<ABWParticles>([](ABWParticles* A) { A->OffEvent = UBWStory::SteamOff; A->BlockerExtent = FVector(30, 130, 160); }, FTransform(FRotator(8, 78, 0)));
	TestTrue(TEXT("blocker of a jet placed at an angle is in level axes"), Q->Blocker->GetComponentRotation().IsNearlyZero(.1));
	TestTrue(TEXT("blocker keeps its thickness along the lane"), Q->Blocker->Bounds.BoxExtent.X < 40);
	TestTrue(TEXT("jet blocks the lane"), P->Blocker->GetCollisionEnabled() != ECollisionEnabled::NoCollision);
	W.Story()->Fire(UBWStory::SteamOff);
	W.Run(.2f);
	TestFalse(TEXT("jet stopped"), P->IsEmitting());
	TestTrue(TEXT("lane is free"), P->Blocker->GetCollisionEnabled() == ECollisionEnabled::NoCollision);
	return true;
}

BW_TEST(FBWLamps, "Brineworks.World.LampFlickerIsBelievable")
bool FBWLamps::RunTest(const FString&)
{
	const float Dt = 1.f / 60.f;
	const int32 Frames = 60 * 180;
	for (EBWLampSource Src : { EBWLampSource::Tube, EBWLampSource::Filament, EBWLampSource::Discharge, EBWLampSource::Led })
	{
		for (EBWLightMode Mode : { EBWLightMode::Flicker, EBWLightMode::Faulty })
		{
			const FString Tag = FString::Printf(TEXT("source %d mode %d"), int32(Src), int32(Mode));
			FBWLampModel A, B;
			A.Init(Mode, Src, 12.3f, true);
			B.Init(Mode, Src, 57.9f, true);
			TArray<float> X;
			double Sum = 0, Diff = 0;
			float Min = 1, Max = 0;
			for (int32 i = 0; i < Frames; ++i)
			{
				const float K = A.Step(Dt, true);
				X.Add(K);
				Sum += K;
				Diff += FMath::Abs(K - B.Step(Dt, true));
				Min = FMath::Min(Min, K);
				Max = FMath::Max(Max, K);
			}
			TestTrue(Tag + TEXT(": lit most of the time"), Sum / Frames > .70);
			TestTrue(Tag + TEXT(": it does flicker"), Min < (Mode == EBWLightMode::Faulty ? .35f : .80f));
			TestTrue(Tag + TEXT(": never reaches zero while powered"), Min >= FBWLampModel::Glow - 1e-4f);
			TestTrue(Tag + TEXT(": never brighter than authored"), Max <= 1.001f);
			TestTrue(Tag + TEXT(": two lamps are not in step"), Diff / Frames > .004);
			int32 Flash = 0, Worst = 0;
			TArray<int32> At;
			bool bHigh = true;
			for (int32 i = 0; i < Frames; ++i)
			{
				if (bHigh && X[i] < .25f) bHigh = false;
				else if (!bHigh && X[i] > .35f) { bHigh = true; ++Flash; At.Add(i); while (At.Num() && At[0] <= i - 60) At.RemoveAt(0); Worst = FMath::Max(Worst, At.Num()); }
			}
			TestTrue(Tag + TEXT(": at most three flashes in any second"), Worst <= 3);
		}
	}
	// steady lamps do not move at all; power restores through a warm-up, not a jump to full
	FBWLampModel S;
	S.Init(EBWLightMode::Steady, EBWLampSource::Tube, 3, true);
	bool bStill = true;
	for (int32 i = 0; i < 3600; ++i) bStill &= FMath::IsNearlyEqual(S.Step(Dt, true), 1.f, 1e-3f);
	TestTrue(TEXT("steady lamp is steady"), bStill);
	FBWLampModel H;
	H.Init(EBWLightMode::Steady, EBWLampSource::Discharge, 3, false);
	TestEqual(TEXT("no power, no light"), H.Step(Dt, false), 0.f);
	float At1 = 0, At15 = 0;
	for (int32 i = 0; i < 900; ++i) { const float K = H.Step(Dt, true); if (i == 60) At1 = K; At15 = K; }
	TestTrue(TEXT("discharge lamp is still weak after a second"), At1 < .35f);
	TestTrue(TEXT("and at full output after fifteen"), At15 > .97f);
	for (int32 i = 0; i < 120; ++i) At15 = H.Step(Dt, false);
	TestEqual(TEXT("dark again without power"), At15, 0.f);

	// in the level the light must stay registered through every drop-out
	FBWWorld W;
	ABWLight* L = W.Add<ABWLight>([](ABWLight* A) { A->Mode = EBWLightMode::Faulty; A->Kind = EBWLightKind::Rect; });
	bool bKept = true;
	float Low = 1;
	for (int32 i = 0; i < 1500; ++i) { W.Run(.02f); bKept &= L->IsLightRegistered(); Low = FMath::Min(Low, L->GetLevel()); }
	TestTrue(TEXT("the lamp dropped out"), Low < .2f);
	TestTrue(TEXT("its light was never taken out of the scene"), bKept);
	return true;
}

BW_TEST(FBWPower, "Brineworks.World.LightsAndRotorFollowPower")
bool FBWPower::RunTest(const FString&)
{
	FBWWorld W;
	ABWLight* On = W.Add<ABWLight>([](ABWLight* A) { A->OnEvent = UBWStory::MainPower; });
	ABWLight* Off = W.Add<ABWLight>([](ABWLight* A) { A->OffEvent = UBWStory::MainPower; });
	ABWSpinner* R = W.Add<ABWSpinner>([](ABWSpinner* A) { A->OnEvent = UBWStory::MainPower; A->IdleRate = 0; A->FullRate = 100; A->SpinUpSeconds = 1; });
	W.Run(.3f);
	TestTrue(TEXT("mains light is dark"), On->GetLevel() < .02f);
	TestTrue(TEXT("battery light burns"), Off->GetLevel() > .5f);
	TestEqual(TEXT("rotor stands"), R->GetRate(), 0.f, .5f);
	W.Story()->Fire(UBWStory::MainPower);
	W.Run(6.f);
	TestTrue(TEXT("mains light burns"), On->GetLevel() > .5f);
	TestTrue(TEXT("battery light is dark"), Off->GetLevel() < .02f);
	TestTrue(TEXT("rotor runs"), R->GetRate() > 80.f);
	return true;
}

BW_TEST(FBWSwapTest, "Brineworks.World.SwitchboardFollowsPower")
bool FBWSwapTest::RunTest(const FString&)
{
	UStaticMesh* A = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Mesh/SM_Ctrl_Mimic.SM_Ctrl_Mimic"));
	UStaticMesh* B = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Mesh/SM_Ctrl_MimicOn.SM_Ctrl_MimicOn"));
	if (!TestNotNull(TEXT("board on battery"), A) || !TestNotNull(TEXT("board on mains"), B)) return false;
	FBWWorld W;
	ABWSwap* S = W.Add<ABWSwap>([&](ABWSwap* X) { X->Mesh->SetStaticMesh(A); X->After = B; X->OnEvent = UBWStory::MainPower; X->Delay = 1; });
	W.Run(2.f);
	TestTrue(TEXT("battery board before the breaker closes"), S->Mesh->GetStaticMesh() == A);
	W.Story()->Fire(UBWStory::MainPower);
	W.Run(.5f);
	TestTrue(TEXT("the displays need a moment"), S->Mesh->GetStaticMesh() == A);
	W.Run(1.2f);
	TestTrue(TEXT("mains board afterwards"), S->Mesh->GetStaticMesh() == B);
	// and the placed board in the level is wired like this
	UWorld* World = LoadObject<UWorld>(nullptr, TEXT("/Game/Maps/L_NB7.L_NB7"));
	if (!TestNotNull(TEXT("map loads"), World)) return false;
	int32 Boards = 0;
	for (AActor* X : World->PersistentLevel->Actors) if (const ABWSwap* P = Cast<ABWSwap>(X)) Boards += P->OnEvent == UBWStory::MainPower && P->Mesh->GetStaticMesh() == A && P->After == B;
	TestEqual(TEXT("switchboards in the level"), Boards, 1);
	return true;
}

BW_TEST(FBWMap, "Brineworks.Map.IsComplete")
bool FBWMap::RunTest(const FString&)
{
	const FString Path = TEXT("/Game/Maps/L_NB7.L_NB7");
	UWorld* World = LoadObject<UWorld>(nullptr, *Path);
	if (!TestNotNull(TEXT("map loads"), World)) return false;
	TSet<FName> Fires, Needs, Tags;
	int32 Starts = 0, Meshes = 0, Lights = 0;
	for (AActor* A : World->PersistentLevel->Actors)
	{
		if (!A) continue;
		for (const FName& T : A->Tags) Tags.Add(T);
		if (A->IsA<APlayerStart>()) ++Starts;
		if (const AStaticMeshActor* M = Cast<AStaticMeshActor>(A))
		{
			++Meshes;
			const UStaticMesh* SM = M->GetStaticMeshComponent()->GetStaticMesh();
			if (!SM) { AddError(FString::Printf(TEXT("%s has no mesh"), *A->GetActorNameOrLabel())); continue; }
			for (int32 i = 0; i < M->GetStaticMeshComponent()->GetNumMaterials(); ++i)
				if (!M->GetStaticMeshComponent()->GetMaterial(i)) AddError(FString::Printf(TEXT("%s slot %d has no material"), *A->GetActorNameOrLabel(), i));
		}
		if (const ABWInteractable* I = Cast<ABWInteractable>(A))
		{
			if (!I->Event.IsNone()) Fires.Add(I->Event);
			Needs.Append(I->Requires);
			if (I->Prompt.IsEmpty()) AddError(FString::Printf(TEXT("%s has no prompt"), *A->GetActorNameOrLabel()));
			if (I->IsA<ABWDoor>() && !Cast<ABWDoor>(I)->LeafA->GetStaticMesh()) AddError(FString::Printf(TEXT("%s has no leaf"), *A->GetActorNameOrLabel()));
			if (I->IsA<ABWLever>() && !Cast<ABWLever>(I)->Handle_->GetStaticMesh()) AddError(FString::Printf(TEXT("%s has no handle"), *A->GetActorNameOrLabel()));
		}
		if (const ABWTrigger* T = Cast<ABWTrigger>(A)) { if (!T->Event.IsNone()) Fires.Add(T->Event); Needs.Append(T->Requires); }
		if (const ABWLight* L = Cast<ABWLight>(A)) { ++Lights; if (!L->OnEvent.IsNone()) Needs.Add(L->OnEvent); if (!L->OffEvent.IsNone()) Needs.Add(L->OffEvent); }
		if (const ABWParticles* P = Cast<ABWParticles>(A)) { if (!P->Material) AddError(FString::Printf(TEXT("%s has no material"), *A->GetActorNameOrLabel())); if (!P->OnEvent.IsNone()) Needs.Add(P->OnEvent); if (!P->OffEvent.IsNone()) Needs.Add(P->OffEvent); }
		if (const ABWSound* S = Cast<ABWSound>(A)) { if (!S->Audio->Sound) AddError(FString::Printf(TEXT("%s has no sound"), *A->GetActorNameOrLabel())); if (!S->OnEvent.IsNone()) Needs.Add(S->OnEvent); if (!S->OffEvent.IsNone()) Needs.Add(S->OffEvent); }
	}
	TestEqual(TEXT("one player start"), Starts, 1);
	TestTrue(TEXT("the level is dressed"), Meshes > 400);
	TestTrue(TEXT("the level is lit"), Lights > 60);
	for (const FName& N : Needs) TestTrue(FString::Printf(TEXT("something fires %s"), *N.ToString()), Fires.Contains(N));
	for (const TCHAR* T : { TEXT("Lock"), TEXT("DoorA"), TEXT("HatchN"), TEXT("Gate"), TEXT("V12"), TEXT("DoorC"), TEXT("DoorE"), TEXT("LogControl"), TEXT("MB1"), TEXT("DoorE2"), TEXT("DoorF"), TEXT("LogLab"), TEXT("DoorF2"), TEXT("DoorB2"), TEXT("HatchE") })
		TestTrue(FString::Printf(TEXT("route object %s exists"), T), Tags.Contains(T));
	return true;
}

BW_TEST(FBWRays, "Brineworks.Render.RaysSeeTheRealGeometry")
bool FBWRays::RunTest(const FString&)
{
	auto Value = [this](const TCHAR* Name) { const IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(Name); return TestNotNull(Name, V) ? V->GetFloat() : -1.f; };
	TestEqual(TEXT("Lumen traces with the ray tracing hardware"), Value(TEXT("r.Lumen.HardwareRayTracing")), 1.f);
	TestEqual(TEXT("reflections shade the material they hit"), Value(TEXT("r.Lumen.HardwareRayTracing.LightingMode")), 2.f);
	TestEqual(TEXT("ray tracing copies are built"), Value(TEXT("r.RayTracing.RayTracingProxies.ProjectEnabled")), 1.f);
	TestEqual(TEXT("three quarters internal resolution"), Value(TEXT("r.ScreenPercentage.Default")), 75.f);

	// the engine drops a preset line silently when the setting is not marked as scalable
	TArray<FString> Lines;
	TestTrue(TEXT("project presets exist"), FFileHelper::LoadFileToStringArray(Lines, *(FPaths::ProjectConfigDir() / TEXT("DefaultScalability.ini"))));
	int32 Checked = 0;
	for (const FString& L : Lines)
	{
		FString K, V;
		if (L.StartsWith(TEXT(";")) || !L.Split(TEXT("="), &K, &V)) continue;
		const IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(*K);
		if (TestNotNull(K + TEXT(" is a setting of this engine"), C)) TestTrue(K + TEXT(" is allowed in presets"), C->TestFlags(ECVF_Scalability));
		++Checked;
	}
	TestTrue(TEXT("presets are not empty"), Checked >= 10);

#if WITH_EDITORONLY_DATA
	UWorld* World = LoadObject<UWorld>(nullptr, TEXT("/Game/Maps/L_NB7.L_NB7"));
	if (!TestNotNull(TEXT("map loads"), World)) return false;
	TSet<const UStaticMesh*> Seen;
	for (AActor* A : World->PersistentLevel->Actors)
	{
		TInlineComponentArray<UStaticMeshComponent*> Parts;
		if (A) A->GetComponents(Parts);
		for (const UStaticMeshComponent* P : Parts)
		{
			const UStaticMesh* M = P->GetStaticMesh();
			if (!M || !M->GetPathName().StartsWith(TEXT("/Game/Mesh/")) || !M->IsNaniteEnabled() || Seen.Contains(M)) continue;
			Seen.Add(M);
			const FMeshRayTracingProxySettings& R = M->GetRayTracingProxySettings();
			if (!R.bEnabled || R.IsPotentiallyReduced()) AddError(M->GetName() + TEXT(": rays hit a simplified copy, run Tools/ue/raymesh.py"));
			// one translucent slot, even an unused one, makes the engine drop Nanite and draw the collapsed fallback instead
			for (const FStaticMaterial& Slot : M->GetStaticMaterials())
				if (Slot.MaterialInterface && IsTranslucentBlendMode(*Slot.MaterialInterface)) AddError(FString::Printf(TEXT("%s: translucent slot %s on a Nanite mesh"), *M->GetName(), *Slot.MaterialSlotName.ToString()));
			if (M->GetSourceModel(0).BuildSettings.MaxLumenMeshCards < 16) AddError(M->GetName() + TEXT(": too few surface cache cards, run Tools/ue/raymesh.py"));
		}
	}
	TestTrue(TEXT("the level is built from Nanite modules"), Seen.Num() > 100);
#endif
	return true;
}

/** The over-shoulder camera has to stay behind the body in narrow rooms instead of being pushed into the head. */
BW_TEST(FBWShoulderPick, "Brineworks.Camera.ShoulderKeepsItsDistance")
bool FBWShoulderPick::RunTest(const FString&)
{
	const auto Pick = [](std::initializer_list<float> Reach, int32 Current) { const TArray<float> R(Reach); return ABWCharacter::PickShoulder(R, 112, Current); };
	TestEqual(TEXT("open room: right shoulder"), Pick({ 165, 165, 165, 165 }, 0), 0);
	TestEqual(TEXT("wall on the right: slide in"), Pick({ 0, 40, 165, 165 }, 0), 2);
	TestEqual(TEXT("stays while it has room and the better places have only just enough"), Pick({ 118, 118, 165, 165 }, 2), 2);
	TestEqual(TEXT("moves up to a better place that has clearly more room"), Pick({ 118, 165, 165, 165 }, 2), 1);
	TestEqual(TEXT("leaves a place that became too narrow"), Pick({ 20, 60, 90, 165 }, 2), 3);
	TestEqual(TEXT("returns once there is clearly room again"), Pick({ 165, 165, 165, 165 }, 2), 0);
	TestEqual(TEXT("corner: takes the roomiest"), Pick({ 20, 60, 90, 30 }, 0), 2);
	return true;
}

/** The control table is the only source of the input mapping and of every on-screen key list: each action has a name, a keyboard key and a gamepad button, and no key does two things. */
BW_TEST(FBWControlTable, "Brineworks.UI.EveryControlIsShownAndUnique")
bool FBWControlTable::RunTest(const FString&)
{
	const TArray<FBWControl>& Table = UBWSettings::Controls();
	for (const TCHAR* Need : { TEXT("Move"), TEXT("Look"), TEXT("Run"), TEXT("CrouchToggle"), TEXT("Use"), TEXT("LampToggle"), TEXT("View"), TEXT("KeyStrip"), TEXT("Menu") })
		TestTrue(FString::Printf(TEXT("%s is in the table"), Need), Table.ContainsByPredicate([Need](const FBWControl& C) { return C.Action == Need; }));
	TSet<FKey> Seen;
	for (const FBWControl& C : Table)
	{
		TestTrue(C.Action.ToString() + TEXT(" has a label and a description"), FCString::Strlen(C.Label) > 0 && FCString::Strlen(C.Hint) > 0);
		TestTrue(C.Action.ToString() + TEXT(" has keys for both devices"), C.Keys.Num() > 0 && C.Pad.Num() > 0);
		for (const TArray<FKey>* L : { &C.Keys, &C.Pad })
			for (const FKey& K : *L)
			{
				TestFalse(K.ToString() + TEXT(" is used once"), Seen.Contains(K));
				Seen.Add(K);
				TestFalse(K.ToString() + TEXT(" has a readable name"), UBWSettings::KeyName(K).IsEmpty());
				TestEqual(K.ToString() + TEXT(" is listed under its own device"), K.IsGamepadKey(), L == &C.Pad);
			}
	}
	return true;
}

/** Presets reach the engine's quality groups, hand-made changes are recognised, silly values are caught, and what is saved comes back. */
BW_TEST(FBWSettingsTest, "Brineworks.UI.SettingsApplyAndPersist")
bool FBWSettingsTest::RunTest(const FString&)
{
	TestTrue(TEXT("the engine uses the game's settings class"), GEngine && GEngine->GetGameUserSettings() && GEngine->GetGameUserSettings()->IsA<UBWSettings>());
	UBWSettings* S = NewObject<UBWSettings>();
	S->SetToDefaults();
	TestEqual(TEXT("default is the quality preset"), S->CurrentPreset(), 2);
	TestEqual(TEXT("default render scale is the measured one"), S->RenderScale, 75.f);
	TestTrue(TEXT("the key strip is on for a new player"), S->bShowKeys);
	for (int32 i = 0; i < 4; ++i)
	{
		S->SetPreset(i);
		TestEqual(TEXT("preset is recognised"), S->CurrentPreset(), i);
		TestTrue(TEXT("Lumen stays on: light and reflections never fall below high"), S->GetGlobalIlluminationQuality() >= 2 && S->GetReflectionQuality() >= 2 && S->GetShadowQuality() >= 2);
	}
	S->SetPreset(2);
	S->SetTextureQuality(1);
	TestEqual(TEXT("one change makes it custom"), S->CurrentPreset(), -1);
	S->RenderScale = 5; S->Volume = 9; S->FieldOfView = 300; S->SetGlobalIlluminationQuality(0);
	S->ClampValues();
	TestTrue(TEXT("values are kept in range"), S->RenderScale == 50 && S->Volume == 1 && S->FieldOfView == 100 && S->GetGlobalIlluminationQuality() == 2);
	S->MouseSpeed = 1.7f; S->bInvertY = true; S->TextSize = 2; S->bShowKeys = false; S->HitLighting = 0;
	const FString File = FPaths::ProjectSavedDir() / TEXT("Automation/settings_test.ini");
	IFileManager::Get().Delete(*File);
	S->SaveConfig(CPF_Config, *File);
	GConfig->Flush(false, File);
	UBWSettings* L = NewObject<UBWSettings>();
	L->SetToDefaults();
	L->LoadConfig(nullptr, *File);
	TestTrue(TEXT("saved values come back"), FMath::IsNearlyEqual(L->MouseSpeed, 1.7f) && L->bInvertY && L->TextSize == 2 && !L->bShowKeys && L->HitLighting == 0);
	return true;
}

#endif
