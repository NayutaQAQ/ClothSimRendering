#include "ClothLabMode.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "DynamicRHI.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/RectLight.h"
#include "EngineUtils.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RenderTimer.h"
#include "UnrealClient.h"

namespace
{
const TCHAR* BodyFolder = TEXT("/Game/Human/Body/Body/SkeletalMeshes/");
const TCHAR* SwatchNames[] = {TEXT("Bare"), TEXT("Layered"), TEXT("Masked"), TEXT("Translucent")};
const TCHAR* FabricNames[] = {TEXT("Twill"), TEXT("Soft satin"), TEXT("Firm canvas")};
const TCHAR* ClipNames[] = {TEXT("idle"), TEXT("walk"), TEXT("run"), TEXT("wave")};
const TCHAR* CaseNames[] = {TEXT("layered_sim"), TEXT("masked_sim"), TEXT("translucent_sim"), TEXT("layered_rigid")};
constexpr int32 CaseCount = UE_ARRAY_COUNT(CaseNames);
constexpr int32 CaptureCount = 10;

template <typename T> T* Asset(const FString& Path)
{
    auto* Result = LoadObject<T>(nullptr, *Path);
    if (!Result) UE_LOG(LogTemp, Error, TEXT("CLOTHLAB missing asset: %s"), *Path);
    return Result;
}

template <typename T> T* Attach(AActor* Actor, USceneComponent* Parent, const TCHAR* Name)
{
    T* Comp = NewObject<T>(Actor, Name);
    Actor->AddInstanceComponent(Comp);
    if (Parent) Comp->SetupAttachment(Parent);
    else Actor->SetRootComponent(Comp);
    Comp->RegisterComponent();
    return Comp;
}
}

AClothLabMode::AClothLabMode()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PostUpdateWork;
    DefaultPawnClass = nullptr;
    HUDClass = AClothLabHUD::StaticClass();
}

void AClothLabMode::BeginPlay()
{
    Super::BeginPlay();
    const TCHAR* Cmd = FCommandLine::Get();
    bBench = FParse::Param(Cmd, TEXT("ClothBench"));
    bCapture = FParse::Param(Cmd, TEXT("ClothCapture"));
    bFullCapture = FParse::Param(Cmd, TEXT("ClothFullCapture"));
    FParse::Value(Cmd, TEXT("ClothSeconds="), Duration);
    FParse::Value(Cmd, TEXT("ClothWarmup="), Warmup);
    FParse::Value(Cmd, TEXT("ClothRepeats="), Repeats);
    FParse::Value(Cmd, TEXT("ClothSides="), Sides);
    FParse::Value(Cmd, TEXT("ClothRows="), Rows);
    Sides = FMath::Clamp(Sides, 16, 96);
    Rows = FMath::Clamp(Rows, 8, 60);
    Warmup = FMath::Clamp(Warmup, 2.0, 60.0);
    Duration = FMath::Clamp(Duration, 2.0, 60.0);
    Repeats = FMath::Clamp(Repeats, 1, 8);
    if (!FParse::Value(Cmd, TEXT("ClothOut="), Output))
        Output = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("ClothLab"));
    Output = FPaths::ConvertRelativePathToFull(Output);
    IFileManager::Get().MakeDirectory(*Output, true);
    Csv = TEXT("run,case,frame,elapsed_s,frame_ms,game_ms,render_ms,gpu_ms,solver_ms,surface_ms,steps,")
          TEXT("edge_strain95,proxy_penetration_cm,pose_s\n");

    AActor* Model = GetWorld()->SpawnActor<AActor>();
    Body = Attach<USkeletalMeshComponent>(Model, nullptr, TEXT("Model"));
    Body->SetSkeletalMesh(Asset<USkeletalMesh>(FString(BodyFolder) + TEXT("Body")));
    Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Body->SetAnimationMode(EAnimationMode::AnimationSingleNode);
    Shell = Attach<USkeletalMeshComponent>(Model, Body, TEXT("Stockings"));
    Shell->SetSkeletalMesh(Asset<USkeletalMesh>(TEXT("/Game/Human/Shell/Stockings/SkeletalMeshes/Stockings")));
    Shell->SetLeaderPoseComponent(Body, true);
    Shell->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Shell->SetCastShadow(false);
    Skirt = Attach<UProceduralMeshComponent>(Model, Body, TEXT("Skirt"));
    Skirt->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Skirt->bUseAsyncCooking = true;

    const TCHAR* MaterialNames[] = {TEXT("M_BodyNeutral"), TEXT("M_BodyLayered"), TEXT("M_SockMasked"), TEXT("M_SockTranslucent")};
    for (const TCHAR* Name : MaterialNames)
        Swatches.Add(UMaterialInstanceDynamic::Create(Asset<UMaterialInterface>(FString(TEXT("/Game/Studio/")) + Name), this));
    SkirtMI = UMaterialInstanceDynamic::Create(Asset<UMaterialInterface>(TEXT("/Game/Studio/M_Skirt")), this);
    Skirt->SetMaterial(0, SkirtMI);
    for (const TCHAR* Name : ClipNames) Clips.Add(Asset<UAnimSequence>(FString(BodyFolder) + TEXT("Body") + Name));
    if (!Body->GetSkeletalMeshAsset() || !Shell->GetSkeletalMeshAsset() || Clips.Contains(nullptr)
        || Swatches.Contains(nullptr) || !SkirtMI || Body->GetBoneIndex(TEXT("pelvis")) == INDEX_NONE)
    {
        UE_LOG(LogTemp, Error, TEXT("CLOTHLAB assets/rig are incomplete"));
        if (bBench || bCapture) FPlatformMisc::RequestExitWithStatus(false, 2);
        return;
    }
    Body->RefreshBoneTransforms();
    RestPelvis = Body->GetSocketTransform(TEXT("pelvis"), RTS_Component);
    const FVector Foot = Body->GetSocketTransform(TEXT("foot_l"), RTS_Component).GetLocation();
    const FVector Toe = Body->GetSocketTransform(TEXT("ball_l"), RTS_Component).GetLocation();
    const FVector ToeDir = Toe - Foot;
    ModelFront = FMath::Abs(ToeDir.Y) > FMath::Abs(ToeDir.X) ?
        FVector(0, FMath::Sign(ToeDir.Y), 0) : FVector(FMath::Sign(ToeDir.X), 0, 0);
    RestWaist = RestPelvis.GetLocation() + ModelFront * 1.4 + FVector(0, 0, 10.0);
    Simulation.Initialize(*Skirt, Sides, Rows, RestWaist);
    UE_LOG(LogTemp, Display, TEXT("CLOTHLAB rig pelvis %s foot %s ball %s front %s; skirt: %d vertices, %d constraints"),
        *RestPelvis.GetLocation().ToString(), *Foot.ToString(), *Toe.ToString(), *ModelFront.ToString(), Simulation.NumVertices(),
        Simulation.NumConstraints());
    Model->SetActorRotation(FRotator(0, -ModelFront.Rotation().Yaw, 0));
    // The simulation and pose both live in model space; world yaw affects both equally.
    for (TActorIterator<ARectLight> It(GetWorld()); It; ++It) Lights.Add(*It);
    Camera = GetWorld()->SpawnActor<ACameraActor>();
    Camera->GetCameraComponent()->SetFieldOfView(45.f);
    Camera->GetCameraComponent()->bConstrainAspectRatio = false;
    if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
        PC->SetViewTarget(Camera);
    SetClip(0);
    SetSwatch(1);
    SetFabric(0);
    if (bBench || bCapture) StageCase(0);
    UpdateCamera();
    bReady = true;
}

void AClothLabMode::SetClip(int32 NewClip)
{
    Clip = NewClip;
    Body->PlayAnimation(Clips[Clip], true);
    Body->SetPosition(0.0f, false);
    if (auto* Instance = Body->GetSingleNodeInstance()) Instance->SetPlaying(bPlaying);
    Simulation.Reset();
}

void AClothLabMode::SetSwatch(int32 NewSwatch)
{
    Swatch = NewSwatch;
    Body->SetMaterial(0, Swatches[Swatch == 1 ? 1 : 0]);
    Shell->SetVisibility(Swatch >= 2);
    if (Swatch >= 2) Shell->SetMaterial(0, Swatches[Swatch]);
}

void AClothLabMode::SetLighting(int32 NewLighting)
{
    Lighting = NewLighting;
    for (ARectLight* L : Lights)
    {
        auto* C = L->GetLightComponent();
        if (L->ActorHasTag(TEXT("Key"))) C->SetIntensity(Lighting == 0 ? 340.f : Lighting == 1 ? 36.f : 48.f);
        if (L->ActorHasTag(TEXT("Fill"))) C->SetIntensity(Lighting == 0 ? 180.f : Lighting == 1 ? 550.f : 36.f);
        if (L->ActorHasTag(TEXT("Rim"))) C->SetIntensity(Lighting == 0 ? 500.f : Lighting == 1 ? 210.f : 850.f);
    }
}

void AClothLabMode::SetFabric(int32 NewFabric)
{
    Fabric = NewFabric;
    const FLinearColor Tint[] = {
        FLinearColor(.084f,.182f,.225f), FLinearColor(.22f,.063f,.103f), FLinearColor(.239f,.169f,.091f),
    };
    const float Roughness[] = {.53f,.34f,.74f};
    const double Stretch[] = {1.0, 2.1, .56}, Bend[] = {1.0, 3.4, .28}, Damping[] = {.989, .992, .978};
    SkirtMI->SetVectorParameterValue(TEXT("Tint"),Tint[Fabric]);
    SkirtMI->SetScalarParameterValue(TEXT("Roughness"),Roughness[Fabric]);
    Simulation.SetMaterialResponse(Stretch[Fabric],Bend[Fabric],Damping[Fabric]);
}

void AClothLabMode::TickInput(float Dt)
{
    APlayerController* PC = GetWorld()->GetFirstPlayerController();
    if (!PC) return;
    const auto Press = [PC](const FKey& K) { return PC->WasInputKeyJustPressed(K); };
    const auto Held = [PC](const FKey& K) { return PC->IsInputKeyDown(K); };
    const auto Axis = [Held](const FKey& Pos, const FKey& Neg) { return int32(Held(Pos))-int32(Held(Neg)); };
    if (Press(EKeys::One)) SetClip(0);
    if (Press(EKeys::Two)) SetClip(1);
    if (Press(EKeys::Three)) SetClip(2);
    if (Press(EKeys::Four)) SetClip(3);
    if (Press(EKeys::SpaceBar))
    {
        bPlaying = !bPlaying;
        Body->GetSingleNodeInstance()->SetPlaying(bPlaying);
    }
    if (!bPlaying && (Held(EKeys::LeftBracket) || Held(EKeys::RightBracket)))
    {
        const float End = Clips[Clip]->GetPlayLength();
        Body->SetPosition(FMath::Clamp(Body->GetPosition() + Dt * Axis(EKeys::RightBracket,EKeys::LeftBracket) * .45f, 0.f, End), false);
    }
    if (Press(EKeys::M)) SetSwatch((Swatch + 1) % UE_ARRAY_COUNT(SwatchNames));
    if (Press(EKeys::L)) SetLighting((Lighting + 1) % 3);
    if (Press(EKeys::J)) SetFabric((Fabric + 1) % UE_ARRAY_COUNT(FabricNames));
    if (Press(EKeys::C)) { bSim = !bSim; Simulation.Reset(); }
    if (Press(EKeys::T)) { bShowStrain = !bShowStrain; SkirtMI->SetScalarParameterValue(TEXT("ShowStrain"), bShowStrain ? 1.f : 0.f); }
    if (Press(EKeys::H)) bShowHud = !bShowHud;
    if (Press(EKeys::F)) { Focus = Focus > 65 ? 39.f : 83.f; Zoom = Focus > 65 ? 442.f : 170.f; }
    if (Press(EKeys::R)) { Yaw = 12; Pitch = 7; Zoom = 442; Focus = 83; }
    if (Press(EKeys::G)) ManualStretch = ManualStretch < 0 ? 0.f : -1.f;
    if (Press(EKeys::F9)) FScreenshotRequest::RequestScreenshot(false);
    Yaw += Axis(EKeys::Right, EKeys::Left) * 75.f * Dt;
    Pitch = FMath::Clamp(Pitch + Axis(EKeys::Up,EKeys::Down) * 48.f * Dt, -10.f, 50.f);
    Zoom = FMath::Clamp(Zoom + Axis(EKeys::X,EKeys::Z) * 200.f * Dt, 115.f, 540.f);
    Coverage = FMath::Clamp(Coverage + Axis(EKeys::Equals,EKeys::Hyphen) * Dt * .4f, .06f, .96f);
    Wind = FMath::Clamp(Wind + Axis(EKeys::W,EKeys::S)*Dt, 0.f, 3.f);
    if (ManualStretch >= 0)
        ManualStretch = FMath::Clamp(ManualStretch + Axis(EKeys::PageUp,EKeys::PageDown)*Dt*.55f,0.f,1.f);
}

void AClothLabMode::UpdateCamera()
{
    const FVector Target(0, 0, Focus);
    const FVector Position = Target + FRotator(Pitch, Yaw, 0.f).Vector() * Zoom;
    Camera->SetActorLocationAndRotation(Position, (Target-Position).Rotation());
}

void AClothLabMode::StageCase(int32 Index)
{
    CaseIndex = Index;
    const int32 Variant = (Index % CaseCount + Index / CaseCount) % CaseCount;
    bSim = Variant != 3;
    bPlaying = true;
    SetClip(1);
    SetSwatch(Variant == 1 ? 2 : Variant == 2 ? 3 : 1);
    SetLighting(0);
    CaseStart = 0;
    CollectStart = 0;
    Frame = 0;
    if (bCapture)
    {
        bSim = true;
        bPlaying = false;
        const bool bScene = Index >= 6;
        const bool bMotion = Index >= 3 && Index < 6;
        SetClip(bMotion ? 2 : Index == 8 ? 3 : Index == 7 ? 1 : 0);
        SetSwatch(bScene ? 1 : 1 + Index % 3);
        SetLighting(Index == 7 ? 2 : Index == 9 ? 1 : 0);
        SetFabric(Index == 7 ? 1 : Index == 9 ? 2 : 0);
        Body->SetPosition(bMotion ? .39f : Index == 8 ? .72f : .22f,false);
        Focus = bScene ? 83.f : 39.f;
        Zoom = bScene ? 442.f : 182.f;
        Yaw = bMotion ? 31.f : Index == 7 ? 110.f : 14.f;
        Pitch = bScene ? 8.f : 3.f;
        SkirtMI->SetScalarParameterValue(TEXT("ShowStrain"), Index == 8 ? 1.f : 0.f);
    }
    else
    {
        UE_LOG(LogTemp, Display, TEXT("CLOTHLAB case %d run %d: %s"), Index, Index / CaseCount + 1, CaseNames[Variant]);
    }
}

void AClothLabMode::RunBench(double Now, double DeltaMs)
{
    if (CaseStart == 0) CaseStart = Now;
    if (Now - CaseStart > Warmup && CollectStart == 0)
    {
        CollectStart = Now;
        Body->SetPosition(0.0f, false);
        Simulation.Reset();
    }
    const double T = CollectStart > 0 ? Now - CollectStart : Now - CaseStart;
    Yaw = 12.f + 26.f * FMath::Sin(T * 1.08);
    Pitch = 7.f;
    Zoom = 240.f;
    Focus = 58.f;
    if (CollectStart <= 0 || T < .55) return;
    const int32 Variant = (CaseIndex % CaseCount + CaseIndex / CaseCount) % CaseCount;
    Csv += FString::Printf(TEXT("%d,%s,%d,%.6f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%d,%.7f,%.5f,%.5f\n"),
        CaseIndex / CaseCount + 1, CaseNames[Variant], Frame++, T, DeltaMs,
        FPlatformTime::ToMilliseconds(GGameThreadTime), FPlatformTime::ToMilliseconds(GRenderThreadTime),
        FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()), Simulation.SolveMs, Simulation.SurfaceMs,
        Simulation.LastSteps, Simulation.Strain95, Simulation.Penetration, LastAnimPos);
    if (T > Duration + .55)
    {
        if (CaseIndex + 1 < CaseCount * Repeats) StageCase(CaseIndex + 1);
        else Finish();
    }
}

void AClothLabMode::RunCapture(double Now)
{
    if (CaseStart == 0.0) CaseStart = Now;
    if (Now - CaseStart > Warmup && Frame == 0)
    {
        const FString Name = CaseIndex < 6 ? FString::Printf(TEXT("%s_%s.png"), CaseIndex < 3 ? TEXT("pose_a") : TEXT("pose_b"),
            SwatchNames[Swatch]) : FString::Printf(TEXT("studio_%d.png"), CaseIndex);
        FScreenshotRequest::RequestScreenshot(FPaths::Combine(Output, Name), false, false);
        Frame = 1;
    }
    else if (Frame == 1 && Now - CaseStart > Warmup + 1.1)
    {
        if (CaseIndex + 1 < (bFullCapture ? CaptureCount : 7)) StageCase(CaseIndex + 1);
        else Finish();
    }
}

void AClothLabMode::Finish()
{
    bFinished = true;
    if (bBench && !FFileHelper::SaveStringToFile(Csv, *FPaths::Combine(Output,TEXT("frames.csv"))))
    {
        UE_LOG(LogTemp, Error, TEXT("CLOTHLAB could not save benchmark data"));
        FPlatformMisc::RequestExitWithStatus(false, 3);
        return;
    }
    UE_LOG(LogTemp, Display, TEXT("CLOTHLAB COMPLETE: %s"), *Output);
    FPlatformMisc::RequestExit(false);
}

void AClothLabMode::Tick(float Delta)
{
    Super::Tick(Delta);
    if (!bReady || bFinished) return;
    if (!bLoggedViewport && GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
    {
        const FIntPoint Size = GEngine->GameViewport->Viewport->GetSizeXY();
        if (Size.X > 0 && Size.Y > 0)
        {
            bLoggedViewport = true;
            UE_LOG(LogTemp, Display, TEXT("CLOTHLAB viewport %dx%d; screen percentage %.1f"),
                Size.X, Size.Y, IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"))->GetFloat());
            int32 WantX = 0, WantY = 0;
            if ((bBench || bCapture) &&
                FParse::Value(FCommandLine::Get(), TEXT("ResX="), WantX) &&
                FParse::Value(FCommandLine::Get(), TEXT("ResY="), WantY) &&
                (Size.X != WantX || Size.Y != WantY))
            {
                UE_LOG(LogTemp, Error, TEXT("CLOTHLAB expected %dx%d; refusing mislabeled data"), WantX, WantY);
                FPlatformMisc::RequestExitWithStatus(false, 4);
                return;
            }
        }
    }
    const double Now = FPlatformTime::Seconds();
    const double FrameDuration = PrevWall > 0 ? (Now - PrevWall) : Delta;
    PrevWall = Now;
    RenderFrameMs = FMath::Lerp(RenderFrameMs, float(FrameDuration * 1000.0), .05f);
    if (!bBench && !bCapture) TickInput(Delta);

    const auto Bone = [this](const TCHAR* Name) { return Body->GetSocketTransform(Name, RTS_Component).GetLocation(); };
    const FTransform Pelvis = Body->GetSocketTransform(TEXT("pelvis"), RTS_Component);
    const FTransform Move = RestPelvis.Inverse() * Pelvis;
    const FVector PL = Bone(TEXT("thigh_l")), PR = Bone(TEXT("thigh_r"));
    const FVector KL = Bone(TEXT("calf_l")), KR = Bone(TEXT("calf_r"));
    const FVector AL = Bone(TEXT("foot_l")), AR = Bone(TEXT("foot_r"));
    const FVector Hip = Pelvis.GetLocation();
    const FSkirtSimulation::FCapsule Columns[] = {
        { Hip + FVector(0,0,0), Hip + FVector(0,0,8), 16.5, 13.8 },
        { PL + ModelFront*2.8 + FVector(0,0,1.1), KL, 12.9, 6.9 },
        { PR + ModelFront*2.8 + FVector(0,0,1.1), KR, 12.9, 6.9 },
        { KL, AL, 6.7, 4.1 },
        { KR, AR, 6.7, 4.1 },
    };
    Simulation.Update(*Skirt, Delta, Move, Columns, Wind, bSim);
    const auto Bend = [](const FVector& P, const FVector& K, const FVector& A) {
        return 1.0 - FVector::DotProduct((K - P).GetSafeNormal(), (A - K).GetSafeNormal());
    };
    CurrentStretch = ManualStretch >= 0 ? ManualStretch : float(FMath::Clamp(FMath::Max(Bend(PL,KL,AL),Bend(PR,KR,AR))*1.25,0.0,1.0));
    for (int32 I = 1; I < Swatches.Num(); ++I)
    {
        Swatches[I]->SetScalarParameterValue(TEXT("Coverage"), Coverage);
        Swatches[I]->SetScalarParameterValue(TEXT("VisualStretch"), CurrentStretch);
    }
    LastAnimPos = Body->GetPosition();
    if (bBench) RunBench(Now, FrameDuration * 1000.0);
    if (bCapture) RunCapture(Now);
    UpdateCamera();
}

FString AClothLabMode::GetOverlayText() const
{
    return FString::Printf(TEXT("CLOTH LAB  |  %s  /  %s %.2fs  /  %s light  /  %.1f ms\n")
        TEXT("Skirt: %s / %s   strain P95 %.1f%%   sock coverage %.2f   visual stretch %.2f\n")
        TEXT("1 idle  2 walk  3 run  4 wave  |  Space pause, [ ] scrub  |  Arrows orbit  Z/X zoom  F close-up  R reset\n")
        TEXT("M socks  J fabric  L lights  C sim  T strain  +/- coverage  W/S wind  G manual stretch + PgUp/Dn  F9 photo  H hide"),
        SwatchNames[Swatch], ClipNames[Clip], LastAnimPos, Lighting == 0 ? TEXT("studio") : Lighting == 1 ? TEXT("side") : TEXT("rim"),
        RenderFrameMs, FabricNames[Fabric], bSim ? TEXT("XPBD") : TEXT("attached"), 100.*Simulation.Strain95, Coverage, CurrentStretch);
}

void AClothLabHUD::DrawHUD()
{
    Super::DrawHUD();
    auto* Lab = Cast<AClothLabMode>(GetWorld()->GetAuthGameMode());
    if (!Canvas || !Lab || !Lab->ShowOverlay()) return;
    const float Scale = FMath::Clamp(Canvas->ClipX/1700.f, .78f, 1.5f);
    DrawRect(FLinearColor(.015f,.024f,.038f,.92f), 14.f, 14.f, 845.f*Scale, 86.f*Scale);
    TArray<FString> Lines;
    Lab->GetOverlayText().ParseIntoArrayLines(Lines);
    for (int32 I = 0; I < Lines.Num(); ++I)
        DrawText(Lines[I], I == 0 ? FLinearColor(.41f,.85f,1.f) : FLinearColor(.80f,.89f,.94f),
            26.f, 20.f + 19.f*I*Scale, GEngine->GetSmallFont(), Scale);
}
