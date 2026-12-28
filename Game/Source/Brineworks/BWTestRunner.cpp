#include "BWTestRunner.h"
#include "AudioMixerBlueprintLibrary.h"
#include "BWCharacter.h"
#include "BWGame.h"
#include "BWInteract.h"
#include "BWMenu.h"
#include "BWSettings.h"
#include "BWStory.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "InputKeyEventArgs.h"
#include "Kismet/GameplayStatics.h"
#include "HAL/PlatformMemory.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RenderTimer.h"
#include "RHI.h"
#include "RHIStats.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UnrealClient.h"

ABWTestRunner::ABWTestRunner()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	PrimaryActorTick.bTickEvenWhenPaused = true;
}

void ABWTestRunner::Load(const FString& File)
{
	if (!FParse::Value(FCommandLine::Get(), TEXT("BWOut="), Out)) Out = FPaths::ProjectSavedDir() / TEXT("BWTest");
	FString Text;
	TArray<TSharedPtr<FJsonValue>> Items;
	if (!FFileHelper::LoadFileToString(Text, *File) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Items))
	{
		UE_LOG(LogTemp, Error, TEXT("BW route could not be read: %s"), *File);
		FPlatformMisc::RequestExitWithStatus(false, 2);
		return;
	}
	for (const TSharedPtr<FJsonValue>& V : Items)
	{
		const TSharedPtr<FJsonObject> O = V->AsObject();
		FStep S;
		S.Op = O->GetStringField(TEXT("op"));
		O->TryGetStringField(TEXT("name"), S.Name);
		O->TryGetNumberField(TEXT("value"), S.Value);
		O->TryGetNumberField(TEXT("pitch"), S.Pitch);
		O->TryGetBoolField(TEXT("flag"), S.bFlag);
		const TArray<TSharedPtr<FJsonValue>>* A;
		if (O->TryGetArrayField(TEXT("p"), A) && A->Num() == 3) S.P = FVector((*A)[0]->AsNumber(), (*A)[1]->AsNumber(), (*A)[2]->AsNumber()) * 100;
		Steps.Add(S);
	}
}

void ABWTestRunner::Begin()
{
	Clock = 0;
	StuckFor = 0;
	BestDist = TNumericLimits<float>::Max();
	Settle = 0;
}

void ABWTestRunner::Next(bool bOk, const FString& Why)
{
	if (Steps.IsValidIndex(At))
	{
		const FStep& S = Steps[At];
		const FString L = FString::Printf(TEXT("%s step %d %s %s %.2fs %s"), bOk ? TEXT("ok") : TEXT("FAIL"), At, *S.Op, *S.Name, Clock, *Why);
		if (!bOk) { ++Failures; UE_LOG(LogTemp, Error, TEXT("BW %s"), *L); } else { UE_LOG(LogTemp, Display, TEXT("BW %s"), *L); }
		Log.Add(L);
	}
	++At;
	Begin();
	if (At >= Steps.Num()) Finish();
}

void ABWTestRunner::Tick(float Dt)
{
	Super::Tick(Dt);
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	ABWCharacter* H = PC ? Cast<ABWCharacter>(PC->GetPawn()) : nullptr;
	if (!H || At >= Steps.Num()) return;
	if (At < 0) H->DisableInput(PC);   // the real mouse and keyboard must not steer a test
	if (At < 0) { Clock += Dt; if (Clock > 3.f) Next(true); return; }
	if (bPerf && Dt > 0)
		Samples.Add({ float(FApp::GetDeltaTime() * 1000), float(FPlatformTime::ToMilliseconds(GGameThreadTime)), float(FPlatformTime::ToMilliseconds(GRenderThreadTime)), float(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles())), Zone, H->GetActorLocation() });
	Clock += Dt;
	const FStep& S = Steps[At];
	auto Face = [&](const FVector& Target, float Rate)
	{
		const FRotator Want = (Target - (H->GetActorLocation() + FVector(0, 0, 70))).Rotation();
		PC->SetControlRotation(FMath::RInterpTo(PC->GetControlRotation(), Want, Dt, Rate));
		return FMath::Abs(FRotator::NormalizeAxis(PC->GetControlRotation().Yaw - Want.Yaw)) < 2.f && FMath::Abs(FRotator::NormalizeAxis(PC->GetControlRotation().Pitch - Want.Pitch)) < 2.f;
	};

	if (S.Op == TEXT("move"))
	{
		const FVector To = S.P - H->GetActorLocation();
		const float D = To.Size2D();
		if (D < (S.Value > 0 ? S.Value : 28.f)) { Next(true, H->GetActorLocation().ToCompactString()); return; }
		H->SetSprint(S.bFlag);
		H->AddMovementInput(To.GetSafeNormal2D(), 1.f);
		const FRotator Want(S.Pitch, To.Rotation().Yaw, 0);
		PC->SetControlRotation(FMath::RInterpTo(PC->GetControlRotation(), Want, Dt, 4.5f));
		if (D < BestDist - 3) { BestDist = D; StuckFor = 0; } else StuckFor += Dt;
		if (StuckFor > 3.f)
		{
			FHitResult Hit; FCollisionQueryParams Q(NAME_None, false, H); const FVector From = H->GetActorLocation() + FVector(0, 0, 6);
			GetWorld()->SweepSingleByChannel(Hit, From, From + To.GetSafeNormal2D() * 60, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(34, 80), Q);
			Next(false, FString::Printf(TEXT("stuck at %s, %.0f cm short, blocked by %s"), *H->GetActorLocation().ToCompactString(), D, Hit.GetActor() ? *Hit.GetActor()->GetActorNameOrLabel() : TEXT("nothing in front")));
			H->SetActorLocation(S.P + FVector(0, 0, 95), false, nullptr, ETeleportType::TeleportPhysics);
		}
	}
	else if (S.Op == TEXT("look")) { if (Face(S.P, S.Value > 0 ? S.Value : 6.f) || Clock > 4) Next(true); }
	else if (S.Op == TEXT("use"))
	{
		ABWInteractable* T = nullptr;
		for (TActorIterator<ABWInteractable> It(GetWorld()); It; ++It) if (It->ActorHasTag(*S.Name)) T = *It;
		if (!T) { Next(false, TEXT("no such interactable")); return; }
		if (!Face(T->FocusPoint(), 7.f) && Clock < 3) return;
		if (H->Focused() != T) { if (Clock > 4) Next(false, FString::Printf(TEXT("focus is %s"), *GetNameSafe(H->Focused()))); return; }
		const bool bStarted = H->TryUse();
		Next(bStarted != S.bFlag, bStarted ? TEXT("used") : TEXT("refused"));   // flag = the use must be refused
	}
	else if (S.Op == TEXT("close")) { H->CloseReader(); Next(true); }
	else if (S.Op == TEXT("event")) { const bool b = UBWStory::Get(this)->Has(*S.Name); if (b) Next(true); else if (Clock > (S.Value > 0 ? S.Value : 8.f)) Next(false, TEXT("event never fired")); }
	else if (S.Op == TEXT("noevent")) { Next(!UBWStory::Get(this)->Has(*S.Name)); }
	else if (S.Op == TEXT("fire")) { UBWStory::Get(this)->Fire(*S.Name); Next(true); }
	else if (S.Op == TEXT("wait")) { if (Clock >= S.Value) Next(true); }
	else if (S.Op == TEXT("zone")) { Zone = S.Name; Next(true); }
	else if (S.Op == TEXT("perf")) { bPerf = S.bFlag; Next(true); }
	else if (S.Op == TEXT("view")) { H->SetThirdPerson(S.bFlag, true); if (Clock > .4f) Next(true); }
	else if (S.Op == TEXT("body"))      // third person has to show the body with at least this many centimetres of room behind the head
	{
		const bool b = H->IsBodyDrawn() && H->CameraDistance() >= S.Value;
		Next(b, FString::Printf(TEXT("camera %.0f cm behind the head, body %s"), H->CameraDistance(), H->IsBodyDrawn() ? TEXT("drawn") : TEXT("hidden")));
	}
	else if (S.Op == TEXT("lamp")) { H->SetFlashlight(S.bFlag); Next(true); }
	else if (S.Op == TEXT("hud")) { ABWHud::bHideAll = !S.bFlag; Next(true); }
	else if (S.Op == TEXT("console")) { GEngine->Exec(GetWorld(), *S.Name); Next(true); }
	else if (S.Op == TEXT("place"))
	{
		// value = yaw; the capsule is dropped on the floor below the point
		if (Settle++ == 0)
		{
			H->GetCharacterMovement()->StopMovementImmediately();
			H->SetActorLocation(S.P + FVector(0, 0, 92), false, nullptr, ETeleportType::TeleportPhysics);
			PC->SetControlRotation(FRotator(S.Pitch, S.Value, 0));
		}
		if (Settle > 6) Next(true);
	}
	else if (S.Op == TEXT("cam"))       // free camera for overview pictures: value = yaw, name = field of view; flag false = back to the player
	{
		if (S.bFlag)
		{
			ACameraActor* C = GetWorld()->SpawnActor<ACameraActor>(S.P, FRotator(S.Pitch, S.Value, 0));
			C->GetCameraComponent()->SetFieldOfView(S.Name.IsEmpty() ? 60.f : FCString::Atof(*S.Name));
			C->GetCameraComponent()->bConstrainAspectRatio = false;
			PC->SetViewTarget(C);
		}
		else PC->SetViewTarget(H);
		Next(true);
	}
	else if (S.Op == TEXT("audio"))     // records the game's own sound for the play video; the picture is black until the recording starts, so both can be lined up (Tests/record.py)
	{
		if (!S.bFlag) { UAudioMixerBlueprintLibrary::StopRecordingOutputToAnyPath(this, EAudioRecordingExportType::WavFile, TEXT("sound"), Out); Next(true); return; }
		if (Settle++ == 0) PC->PlayerCameraManager->SetManualCameraFade(1, FLinearColor::Black, false);
		if (Clock < 4) return;
		UAudioMixerBlueprintLibrary::StartRecordingOutput(this, 600);
		PC->PlayerCameraManager->SetManualCameraFade(0, FLinearColor::Black, false);
		Next(true);
	}
	else if (S.Op == TEXT("shot"))
	{
		if (Settle == 0) PC->SetControlRotation(PC->GetControlRotation());
		const int32 Wait = S.Value > 0 ? int32(S.Value) : 40;   // frames for Lumen, TSR and streaming to settle
		if (++Settle == Wait) FScreenshotRequest::RequestScreenshot(Out / (S.Name + TEXT(".png")), false, false);
		if (Settle > Wait + 3) Next(true);
	}
	else if (S.Op == TEXT("burst") || S.Op == TEXT("follow"))
	{
		// value = number of consecutive frames at a fixed 60 Hz step, pitch = sideways camera speed in cm/s (0 = still); follow = the same without settling first
		FApp::SetFixedDeltaTime(1. / 60.);
		FApp::SetUseFixedTimeStep(true);
		const int32 Wait = S.Op == TEXT("follow") ? 1 : 90, N = FMath::Max(1, int32(S.Value));
		if (S.Pitch != 0) H->SetActorLocation(H->GetActorLocation() + FRotationMatrix(FRotator(0, PC->GetControlRotation().Yaw, 0)).GetUnitAxis(EAxis::Y) * S.Pitch / 60.f, false, nullptr, ETeleportType::TeleportPhysics);
		if (++Settle >= Wait && Settle < Wait + N) FScreenshotRequest::RequestScreenshot(Out / FString::Printf(TEXT("%s_%03d.png"), *S.Name, Settle - Wait), false, false);
		if (Settle >= Wait + N + (Wait > 1 ? 3 : 0)) { if (!Steps.IsValidIndex(At + 2) || Steps[At + 2].Op != TEXT("follow")) FApp::SetUseFixedTimeStep(false); Next(true); }
	}
	else if (S.Op == TEXT("input")) { if (S.bFlag) H->EnableInput(PC); else H->DisableInput(PC); Next(true); }
	else if (S.Op == TEXT("title")) { if (ABWHud* D = Cast<ABWHud>(PC->GetHUD())) D->ShowTitle(); Next(true); }
	else if (S.Op == TEXT("key"))       // goes the way a real key goes: to the menu while one is open, otherwise to the game; value = seconds held
	{
		ABWHud* D = Cast<ABWHud>(PC->GetHUD());
		const FKey K(*S.Name);
		if (!D || !K.IsValid()) { Next(false, TEXT("no such key")); return; }
		FSlateApplication& App = FSlateApplication::Get();
		if (Settle == 0) bKeyToMenu = D->MenuPage() != EBWPage::None;
		const FKeyEvent Slate(K, FModifierKeysState(), 0, false, 0, 0);
		FViewport* View = GEngine->GameViewport ? GEngine->GameViewport->Viewport : nullptr;
		auto Send = [&](EInputEvent E) { PC->InputKey(FInputKeyEventArgs(View, FInputDeviceId::CreateFromInternalId(0), K, E, E == IE_Pressed ? 1.f : 0.f, false, FPlatformTime::Cycles64())); };
		if (Settle++ == 0) { if (bKeyToMenu) App.ProcessKeyDownEvent(Slate); else { FBWDevice::bPad = K.IsGamepadKey(); Send(IE_Pressed); } }
		else if (Clock > FMath::Max(.12f, S.Value) || UGameplayStatics::IsGamePaused(this)) { if (bKeyToMenu) App.ProcessKeyUpEvent(Slate); else Send(IE_Released); Next(true); }
	}
	else if (S.Op == TEXT("mouse"))     // value = sideways, pitch = up; the view has to turn right and up for positive numbers
	{
		if (Settle++ == 0)
		{
			AimBefore = PC->GetControlRotation();
			FViewport* View = GEngine->GameViewport ? GEngine->GameViewport->Viewport : nullptr;
			for (const TPair<FKey, float>& A : { TPair<FKey, float>(EKeys::MouseX, S.Value), TPair<FKey, float>(EKeys::MouseY, S.Pitch) }) PC->InputKey(FInputKeyEventArgs(View, FInputDeviceId::CreateFromInternalId(0), A.Key, IE_Axis, A.Value, false, FPlatformTime::Cycles64()));
		}
		if (Settle < 6) return;
		const FRotator Turn = (PC->GetControlRotation() - AimBefore).GetNormalized();
		Next(Turn.Yaw * S.Value >= 0 && Turn.Pitch * S.Pitch >= 0 && (S.Value == 0 || Turn.Yaw != 0) && (S.Pitch == 0 || Turn.Pitch != 0), FString::Printf(TEXT("turned %.1f right, %.1f up"), Turn.Yaw, Turn.Pitch));
	}
	else if (S.Op == TEXT("menu"))      // which page is open; waits up to value seconds
	{
		static const TCHAR* Names[] = { TEXT("None"), TEXT("Title"), TEXT("Main"), TEXT("Pause"), TEXT("Settings"), TEXT("Controls"), TEXT("Confirm"), TEXT("Ending") };
		ABWHud* D = Cast<ABWHud>(PC->GetHUD());
		const FString Page = D ? Names[int32(D->MenuPage())] : TEXT("no HUD");
		const bool b = Page == S.Name && D->InTitle() == (S.Name == TEXT("Title") || S.Name == TEXT("Main") || S.bFlag) && UGameplayStatics::IsGamePaused(this) == (S.Pitch > 0);
		if (b) Next(true, D->GetMenu() ? D->GetMenu()->RowName(D->GetMenu()->Selected()) : FString());
		else if (Clock > FMath::Max(.5f, S.Value)) Next(false, FString::Printf(TEXT("page %s, title %d, paused %d"), *Page, D && D->InTitle(), UGameplayStatics::IsGamePaused(this)));
	}
	else if (S.Op == TEXT("setting"))   // name = property, value = what it has to be
	{
		const UBWSettings* Set = UBWSettings::Get();
		const FProperty* P = Set ? Set->GetClass()->FindPropertyByName(*S.Name) : nullptr;
		FString V;
		if (P) P->ExportTextItem_InContainer(V, Set, nullptr, nullptr, PPF_None);
		const float Have = V == TEXT("True") ? 1 : V == TEXT("False") ? 0 : FCString::Atof(*V);
		Next(P && FMath::IsNearlyEqual(Have, S.Value, .01f), FString::Printf(TEXT("is %s"), *V));
	}
	else if (S.Op == TEXT("uishot"))    // like shot, with the menus and the overlay in the picture
	{
		const int32 Wait = S.Value > 0 ? int32(S.Value) : 40;
		if (++Settle == Wait) FScreenshotRequest::RequestScreenshot(Out / (S.Name + TEXT(".png")), true, false);
		if (Settle > Wait + 3) Next(true);
	}
	else Next(false, TEXT("unknown op"));
}

void ABWTestRunner::Finish()
{
	TSharedRef<FJsonObject> J = MakeShared<FJsonObject>();
	J->SetNumberField(TEXT("failures"), Failures);
	J->SetNumberField(TEXT("steps"), Steps.Num());
	TArray<TSharedPtr<FJsonValue>> L;
	for (const FString& S : Log) L.Add(MakeShared<FJsonValueString>(S));
	J->SetArrayField(TEXT("log"), L);
	TArray<TSharedPtr<FJsonValue>> E;
	for (FName N : UBWStory::Get(this)->History()) E.Add(MakeShared<FJsonValueString>(N.ToString()));
	J->SetArrayField(TEXT("events"), E);
	FTextureMemoryStats Tex;
	RHIGetTextureMemoryStats(Tex);
	const FPlatformMemoryStats Mem = FPlatformMemory::GetStats();
	J->SetNumberField(TEXT("ram_used_mb"), double(Mem.UsedPhysical) / 1048576);
	J->SetNumberField(TEXT("texture_streaming_mb"), double(Tex.StreamingMemorySize) / 1048576);
	J->SetNumberField(TEXT("dedicated_vram_mb"), double(Tex.DedicatedVideoMemory) / 1048576);
	J->SetStringField(TEXT("gpu"), GRHIAdapterName);
	const FIntPoint Size = GEngine->GameViewport ? GEngine->GameViewport->Viewport->GetSizeXY() : FIntPoint::ZeroValue;
	J->SetStringField(TEXT("resolution"), FString::Printf(TEXT("%dx%d"), Size.X, Size.Y));

	FString Csv = TEXT("frame_ms,game_ms,render_ms,gpu_ms,zone,x,y,z\n");
	TMap<FString, TArray<float>> By;
	TMap<FString, TArray<float>> Gpu;
	for (const FSample& S : Samples)
	{
		Csv += FString::Printf(TEXT("%.3f,%.3f,%.3f,%.3f,%s,%.0f,%.0f,%.0f\n"), S.Ms, S.Game, S.Render, S.Gpu, *S.Zone, S.P.X, S.P.Y, S.P.Z);
		By.FindOrAdd(S.Zone).Add(S.Ms); By.FindOrAdd(TEXT("all")).Add(S.Ms);
		Gpu.FindOrAdd(S.Zone).Add(S.Gpu); Gpu.FindOrAdd(TEXT("all")).Add(S.Gpu);
	}
	auto Stats = [](TArray<float> A)
	{
		TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
		A.Sort();
		double Sum = 0;
		for (float V : A) Sum += V;
		O->SetNumberField(TEXT("frames"), A.Num());
		O->SetNumberField(TEXT("avg"), Sum / FMath::Max(1, A.Num()));
		for (int32 P : { 50, 95, 99 }) O->SetNumberField(FString::Printf(TEXT("p%d"), P), A.Num() ? A[FMath::Min(A.Num() - 1, A.Num() * P / 100)] : 0);
		O->SetNumberField(TEXT("max"), A.Num() ? A.Last() : 0);
		return O;
	};
	TSharedRef<FJsonObject> F = MakeShared<FJsonObject>(), G = MakeShared<FJsonObject>();
	for (const auto& K : By) F->SetObjectField(K.Key, Stats(K.Value));
	for (const auto& K : Gpu) G->SetObjectField(K.Key, Stats(K.Value));
	J->SetObjectField(TEXT("frame_ms"), F);
	J->SetObjectField(TEXT("gpu_ms"), G);
	FString Text;
	FJsonSerializer::Serialize(J, TJsonWriterFactory<>::Create(&Text));
	FFileHelper::SaveStringToFile(Text, *(Out / TEXT("report.json")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	if (Samples.Num()) FFileHelper::SaveStringToFile(Csv, *(Out / TEXT("frames.csv")));
	UE_LOG(LogTemp, Display, TEXT("BW route finished, %d failures"), Failures);
	FPlatformMisc::RequestExitWithStatus(false, Failures ? 1 : 0);
}
