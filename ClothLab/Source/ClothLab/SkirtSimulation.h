#pragma once

#include "CoreMinimal.h"
#include "ProceduralMeshComponent.h"

// A small baseline solver for a skirt, in centimetres. Bone capsules are sent in mesh space.
class FSkirtSimulation
{
public:
    struct FCapsule { FVector A, B; double RadiusA, RadiusB; };
    void Initialize(UProceduralMeshComponent& Surface, int32 Around, int32 Down, const FVector& Waist);
    void Reset();
    void SetMaterialResponse(double Stretch, double Bend, double VelocityRetention);
    void Update(UProceduralMeshComponent& Surface, float Delta, const FTransform& RestToCurrent,
                TConstArrayView<FCapsule> Collision, float Wind, bool bSimulate);
    double Strain95 = 0.0; // Dimensionless positive edge extension.
    double Penetration = 0.0; // Maximum vertex penetration in the proxy capsules, cm.
    double SolveMs = 0.0;
    double SurfaceMs = 0.0;
    int32 LastSteps = 0;
    int32 NumVertices() const { return Positions.Num(); }
    int32 NumConstraints() const { return Links.Num(); }

private:
    struct FLink { int32 A, B; double RestLength, Compliance, Lambda; bool bStructural; };
    TArray<FLink> Links;
    TArray<FVector> Rest, Positions, Previous, Normals;
    TArray<FVector2D> UVs;
    TArray<FLinearColor> Colors;
    TArray<int32> Indices;
    TArray<FProcMeshTangent> Tangents;
    TArray<double> StrainSamples;
    TArray<int32> EdgeCounts;
    double Accum = 0.0, SimTime = 0.0;
    double StretchScale = 1.0, BendScale = 1.0, Retention = .989;
    int32 Sides = 0;
    bool bReady = false;
    FTransform LastFrameTransform;
    TArray<FCapsule> LastFrameCollision;
    void AddLink(int32 A, int32 B, double Compliance, bool bStructural);
    void Upload(UProceduralMeshComponent& Surface, bool bCreate);
    void Step(double H, const FTransform& Xform, TConstArrayView<FCapsule> Collision, float Wind);
};
