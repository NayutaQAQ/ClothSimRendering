#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "SkirtSimulation.h"
#include "ClothLabMode.generated.h"

class ACameraActor;
class ARectLight;
class USkeletalMeshComponent;
class UAnimSequence;
class UMaterialInstanceDynamic;

UCLASS()
class AClothLabMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    AClothLabMode();
    void BeginPlay() override;
    void Tick(float Delta) override;
    FString GetOverlayText() const;
    bool ShowOverlay() const { return !bBench && !bCapture && bShowHud; }

private:
    UPROPERTY() TObjectPtr<USkeletalMeshComponent> Body;
    UPROPERTY() TObjectPtr<USkeletalMeshComponent> Shell;
    UPROPERTY() TObjectPtr<UProceduralMeshComponent> Skirt;
    UPROPERTY() TObjectPtr<ACameraActor> Camera;
    UPROPERTY() TArray<TObjectPtr<ARectLight>> Lights;
    UPROPERTY() TArray<TObjectPtr<UAnimSequence>> Clips;
    UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> Swatches;
    UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> SkirtMI;
    FSkirtSimulation Simulation;
    FTransform RestPelvis;
    FVector RestWaist;
    FVector ModelFront = FVector::ForwardVector;
    float Yaw = 12, Pitch = 7, Zoom = 442, Focus = 83;
    float Coverage = .48f, Wind = .75f, ManualStretch = -1;
    float CurrentStretch = 0, RenderFrameMs = 0;
    float LastAnimPos = 0;
    int32 Clip = 0, Swatch = 1, Lighting = 0, Fabric = 0, CaseIndex = 0, Repeats = 2;
    int32 Rows = 22, Sides = 40;
    bool bPlaying = true, bSim = true, bShowStrain = false, bShowHud = true;
    bool bBench = false, bCapture = false, bFullCapture = false, bFinished = false, bReady = false, bLoggedViewport = false;
    double PrevWall = 0, CaseStart = 0, CollectStart = 0, Duration = 7.0, Warmup = 3.5;
    FString Output;
    FString Csv;
    int32 Frame = 0;
    void TickInput(float Dt);
    void SetClip(int32 NewClip);
    void SetSwatch(int32 NewSwatch);
    void SetLighting(int32 NewLighting);
    void SetFabric(int32 NewFabric);
    void StageCase(int32 Index);
    void RunBench(double Now, double DeltaMs);
    void RunCapture(double Now);
    void UpdateCamera();
    void Finish();
};

UCLASS()
class AClothLabHUD : public AHUD
{
    GENERATED_BODY()
public:
    void DrawHUD() override;
};
