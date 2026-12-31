#include "SkirtSimulation.h"
#include "HAL/PlatformTime.h"

namespace
{
constexpr double H = 1.0 / 120.0;
constexpr int32 Passes = 6;
constexpr int32 MaxSteps = 8;

FVector CapsuleCenter(const FVector& P, const FSkirtSimulation::FCapsule& C, double& Radius)
{
    const FVector D = C.B - C.A;
    const double T = FMath::Clamp(FVector::DotProduct(P - C.A, D) / FMath::Max(D.SizeSquared(), 0.0001), 0.0, 1.0);
    Radius = FMath::Lerp(C.RadiusA, C.RadiusB, T);
    return C.A + T * D;
}
}

void FSkirtSimulation::AddLink(int32 A, int32 B, double C, bool bStructural)
{
    Links.Add({A, B, FVector::Distance(Rest[A], Rest[B]), C, 0.0, bStructural});
    if (bStructural) { ++EdgeCounts[A]; ++EdgeCounts[B]; }
}

void FSkirtSimulation::Initialize(UProceduralMeshComponent& Surface, int32 Around, int32 Down, const FVector& Waist)
{
    Sides = Around;
    for (int32 V = 0; V <= Down; ++V)
    {
        const double T = double(V) / Down;
        for (int32 U = 0; U < Sides; ++U)
        {
            const double A = 2.0 * PI * U / Sides;
            const double Pleat = FMath::Cos(A * 8.0) * (0.15 + 2.3 * T);
            const double PitchFront = 0.5 * FMath::Cos(A);
            Rest.Add(Waist + FVector(
                FMath::Cos(A) * (FMath::Lerp(18.0, 35.5, T) + Pleat),
                FMath::Sin(A) * (FMath::Lerp(15.0, 32.5, T) + Pleat),
                -36.0 * T + PitchFront * T));
            UVs.Add(FVector2D(double(U) / Sides, T));
        }
    }
    EdgeCounts.Init(0, Rest.Num());
    const auto At = [this](int32 V, int32 U) { return V * Sides + (U % Sides); };
    for (int32 V = 0; V <= Down; ++V)
    {
        for (int32 U = 0; U < Sides; ++U)
        {
            const int32 A = At(V, U), B = At(V, U + 1);
            AddLink(A, B, 0.000002, true);
            AddLink(A, At(V, U + 2), 0.00055, false);
            if (V + 2 <= Down) AddLink(A, At(V + 2, U), 0.00055, false);
            if (V < Down)
            {
                const int32 C = At(V + 1, U), D = At(V + 1, U + 1);
                Indices.Append({A, C, B, B, C, D});
                AddLink(A, C, 0.0000015, true);
                AddLink(A, D, 0.000012, false);
                AddLink(B, C, 0.000012, false);
            }
        }
    }
    Reset();
    Upload(Surface, true);
}

void FSkirtSimulation::Reset()
{
    bReady = false;
    Positions = Rest;
    Previous = Rest;
    Accum = 0;
    SimTime = 0;
    LastSteps = 0;
    Strain95 = Penetration = SolveMs = SurfaceMs = 0;
}

void FSkirtSimulation::SetMaterialResponse(double Stretch, double Bend, double VelocityRetention)
{
    StretchScale = Stretch;
    BendScale = Bend;
    Retention = VelocityRetention;
    Reset();
}

void FSkirtSimulation::Step(double StepSize, const FTransform& Xform, TConstArrayView<FCapsule> Collision, float Wind)
{
    SimTime += StepSize;
    for (int32 I = 0; I < Sides; ++I)
    {
        Positions[I] = Xform.TransformPosition(Rest[I]);
        Previous[I] = Positions[I];
    }
    const FVector Air(240.0 * FMath::Sin(2.4 * SimTime), 205.0 + 290.0 * FMath::Sin(3.3 * SimTime), 105.0);
    for (int32 I = Sides; I < Positions.Num(); ++I)
    {
        const FVector P = Positions[I];
        Positions[I] += Retention * (P - Previous[I]) + (FVector(0, 0, -980.0) + Wind * Air) * FMath::Square(StepSize);
        Previous[I] = P;
    }
    for (FLink& Link : Links) Link.Lambda = 0;
    for (int32 Iter = 0; Iter < Passes; ++Iter)
    {
        for (FLink& Link : Links)
        {
            const double WA = Link.A >= Sides ? 1.0 : 0.0;
            const double WB = Link.B >= Sides ? 1.0 : 0.0;
            if (WA + WB == 0) continue;
            const FVector D = Positions[Link.A] - Positions[Link.B];
            const double L = D.Size();
            if (L < 1.e-6) continue;
            const double Response = Link.Compliance > .0001 ? BendScale : StretchScale;
            const double Alpha = Response * Link.Compliance / FMath::Square(StepSize);
            const double DL = (Link.RestLength - L - Alpha * Link.Lambda) / (WA + WB + Alpha);
            Link.Lambda += DL;
            const FVector C = (DL / L) * D;
            Positions[Link.A] += WA * C;
            Positions[Link.B] -= WB * C;
        }
        for (int32 I = Sides; I < Positions.Num(); ++I)
        {
            FVector& P = Positions[I];
            for (const FCapsule& C : Collision)
            {
                double R;
                const FVector Center = CapsuleCenter(P, C, R);
                const FVector D = P - Center;
                const double SS = D.SizeSquared();
                if (SS < R * R && SS > 1.e-9)
                {
                    const FVector Dir = D / FMath::Sqrt(SS);
                    P = Center + R * Dir;
                    // Remove a fraction of local tangential motion on contact.
                    if (Iter == 0)
                    {
                        const FVector Motion = P - Previous[I];
                        Previous[I] += .18 * (Motion - Dir * FVector::DotProduct(Dir, Motion));
                    }
                }
            }
            P.Z = FMath::Max(P.Z, 0.3);
        }
    }
}

void FSkirtSimulation::Update(UProceduralMeshComponent& Surface, float Delta,
    const FTransform& RestToCurrent, TConstArrayView<FCapsule> Collision, float Wind, bool bSimulate)
{
    const double Start = FPlatformTime::Seconds();
    if (!bReady || !bSimulate)
    {
        for (int32 I = 0; I < Rest.Num(); ++I) Positions[I] = RestToCurrent.TransformPosition(Rest[I]);
        Previous = Positions;
        LastFrameTransform = RestToCurrent;
        LastFrameCollision.Reset(Collision.Num());
        LastFrameCollision.Append(Collision.GetData(), Collision.Num());
        bReady = true;
    }
    LastSteps = 0;
    if (bSimulate)
    {
        const double Elapsed = FMath::Clamp(double(Delta), 0.0, H * MaxSteps);
        double At = H - Accum;
        Accum += Elapsed;
        TArray<FCapsule, TInlineAllocator<8>> Shapes;
        Shapes.SetNum(Collision.Num());
        while (Accum >= H && LastSteps < MaxSteps)
        {
            const double T = FMath::Clamp(At / FMath::Max(Elapsed, 1.e-8), 0.0, 1.0);
            FTransform Mid;
            Mid.Blend(LastFrameTransform, RestToCurrent, T);
            for (int32 I = 0; I < Collision.Num(); ++I)
            {
                const FCapsule& A = LastFrameCollision[I];
                const FCapsule& B = Collision[I];
                Shapes[I] = {FMath::Lerp(A.A, B.A, T), FMath::Lerp(A.B, B.B, T), B.RadiusA, B.RadiusB};
            }
            Step(H, Mid, Shapes, Wind);
            ++LastSteps;
            Accum -= H;
            At += H;
        }
        LastFrameTransform = RestToCurrent;
        for (int32 I = 0; I < Collision.Num(); ++I) LastFrameCollision[I] = Collision[I];
    }
    SolveMs = (FPlatformTime::Seconds() - Start) * 1000.0;

    const double SurfaceStart = FPlatformTime::Seconds();
    Colors.Init(FLinearColor(0, 0, 0, 1), Positions.Num());
    StrainSamples.Reset();
    Penetration = 0;
    for (const FLink& Link : Links)
    {
        if (!Link.bStructural) continue;
        const double Strain = FMath::Max(0.0, FVector::Distance(Positions[Link.A], Positions[Link.B]) / Link.RestLength - 1.0);
        StrainSamples.Add(Strain);
        Colors[Link.A].R += float(Strain / EdgeCounts[Link.A]);
        Colors[Link.B].R += float(Strain / EdgeCounts[Link.B]);
    }
    StrainSamples.Sort();
    Strain95 = StrainSamples.IsEmpty() ? 0.0 : StrainSamples[int32(.95 * (StrainSamples.Num() - 1))];
    for (int32 I = Sides; I < Positions.Num(); ++I)
    {
        for (const FCapsule& C : Collision)
        {
            double R;
            const FVector Center = CapsuleCenter(Positions[I], C, R);
            Penetration = FMath::Max(Penetration, R - FVector::Distance(Positions[I], Center));
        }
    }
    Upload(Surface, false);
    SurfaceMs = (FPlatformTime::Seconds() - SurfaceStart) * 1000.0;
}

void FSkirtSimulation::Upload(UProceduralMeshComponent& Surface, bool bCreate)
{
    Normals.Init(FVector::ZeroVector, Positions.Num());
    Tangents.SetNum(Positions.Num());
    for (int32 I = 0; I < Indices.Num(); I += 3)
    {
        const int32 A = Indices[I], B = Indices[I+1], C = Indices[I+2];
        const FVector N = FVector::CrossProduct(Positions[B] - Positions[A], Positions[C] - Positions[A]);
        Normals[A] += N; Normals[B] += N; Normals[C] += N;
    }
    for (int32 I = 0; I < Positions.Num(); ++I)
    {
        Normals[I].Normalize();
        const int32 At = I % Sides;
        Tangents[I] = FProcMeshTangent((Positions[I - At + (At + 1) % Sides] - Positions[I]).GetSafeNormal(), false);
    }
    if (bCreate)
    {
        Colors.Init(FLinearColor(0, 0, 0, 1), Positions.Num());
        Surface.CreateMeshSection_LinearColor(0, Positions, Indices, Normals, UVs, Colors, Tangents, false);
    }
    else Surface.UpdateMeshSection_LinearColor(0, Positions, Normals, UVs, Colors, Tangents);
}
