// NOT COMPILED, NOT TESTED. See PGAimMeshComponent.h and mac_join/README.md.
#include "PGAimMeshComponent.h"

#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "GameFramework/Character.h"
#include "TwoBoneIK.h"               // module AnimationCore

namespace
{
/** How much each part of the body follows the aim pose. Everything below the spine stays with the sample. */
float AimWeight(const FName Bone)
{
	static const TMap<FName, float> Spine = {
		{ TEXT("spine_01"), 0.10f }, { TEXT("spine_02"), 0.25f }, { TEXT("spine_03"), 0.45f },
		{ TEXT("spine_04"), 0.65f }, { TEXT("spine_05"), 0.80f },
		{ TEXT("neck_01"), 0.70f }, { TEXT("neck_02"), 0.70f }, { TEXT("head"), 0.70f } };
	if (const float* W = Spine.Find(Bone)) { return *W; }
	return -1.f;                     // not named here: take the parent's value (arms and fingers: 1)
}

struct FPGAimProxy : public FAnimInstanceProxy
{
	explicit FPGAimProxy(UAnimInstance* In) : FAnimInstanceProxy(In) {}

	FPGAimState S;

	virtual void PreUpdate(UAnimInstance* In, float DeltaSeconds) override
	{
		FAnimInstanceProxy::PreUpdate(In, DeltaSeconds);
		S = CastChecked<UPGAimAnimInstance>(In)->State;
	}

	virtual bool Evaluate(FPoseContext& Output) override
	{
		const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
		const FReferenceSkeleton& Ref = Bones.GetReferenceSkeleton();
		const int32 Num = Ref.GetNum();
		if (S.Body.Num() != Num) { Output.ResetToRefPose(); return true; }

		// The aim pose as local transforms, then in mesh space.
		TArray<FTransform> AimLocal = Ref.GetRefBonePose();
		const bool bHasPose = S.Pose != nullptr;
		if (bHasPose)
		{
			FPoseContext Sampled(Output);
			Sampled.ResetToRefPose();
			FAnimationPoseData Data(Sampled);
			S.Pose->GetAnimationPose(Data, FAnimExtractContext(static_cast<double>(S.PoseTime)));
			for (const FCompactPoseBoneIndex I : Sampled.Pose.ForEachBoneIndex())
			{
				AimLocal[Bones.MakeMeshPoseIndex(I).GetInt()] = Sampled.Pose[I];
			}
		}
		TArray<FTransform> AimMesh, Local, Mesh;
		TArray<float> Weight;
		AimMesh.SetNum(Num); Local.SetNum(Num); Mesh.SetNum(Num); Weight.SetNumZeroed(Num);

		const int32 HandR = Ref.FindBoneIndex(TEXT("hand_r")), HandL = Ref.FindBoneIndex(TEXT("hand_l"));
		const int32 ClavR = Ref.FindBoneIndex(TEXT("clavicle_r")), ClavL = Ref.FindBoneIndex(TEXT("clavicle_l"));
		// The mannequin looks along +Y in its own space, so its right is -X: muzzle up = turn about -X... see KickTurn.
		const FVector Right(-1.0, 0.0, 0.0), Ahead(0.0, 1.0, 0.0);
		const FQuat KickTurn(Right, FMath::DegreesToRadians(-S.KickDegrees));
		const FVector KickMove = S.Turn.RotateVector(Ahead) * -S.KickBack;

		for (int32 I = 0; I < Num; ++I)                       // parents always come first
		{
			const int32 P = Ref.GetParentIndex(I);
			const FName Name = Ref.GetBoneName(I);
			AimMesh[I] = P >= 0 ? AimLocal[I] * AimMesh[P] : AimLocal[I];
			Local[I] = P >= 0 ? S.Body[I].GetRelativeTransform(S.Body[P]) : S.Body[I];

			const bool bArm = I == ClavR || I == ClavL;
			const float Own = AimWeight(Name);
			Weight[I] = Own >= 0.f ? Own : bArm ? 1.f : P >= 0 ? Weight[P] : 0.f;

			// Fingers of the right hand hold the grip all the time, whatever the arm does.
			if (bHasPose && HandR >= 0 && I != HandR && Ref.BoneIsChildOf(I, HandR))
			{
				Local[I].SetRotation(AimLocal[I].GetRotation());
				Mesh[I] = Local[I] * Mesh[P];
				continue;
			}
			Mesh[I] = P >= 0 ? Local[I] * Mesh[P] : Local[I];
			const float W = Weight[I] * S.Aim;
			if (bHasPose && P >= 0 && W > KINDA_SMALL_NUMBER)
			{
				const bool bInArm = Weight[I] >= 1.f;
				const FQuat Goal = S.Turn * (bInArm ? KickTurn : FQuat::Identity) * AimMesh[I].GetRotation();
				Mesh[I].SetRotation(FQuat::Slerp(Mesh[I].GetRotation(), Goal, W).GetNormalized());
				if (bArm) { Mesh[I].AddToTranslation(KickMove * S.Aim); }
				Local[I] = Mesh[I].GetRelativeTransform(Mesh[P]);
			}
		}

		// Left hand: exactly where the pose has it, measured from the right hand.
		const float L = S.LeftHand * S.Aim;
		if (bHasPose && HandR >= 0 && HandL >= 0 && L > KINDA_SMALL_NUMBER)
		{
			const int32 Lower = Ref.GetParentIndex(HandL), Upper = Ref.GetParentIndex(Lower);
			const FTransform Goal = AimMesh[HandL].GetRelativeTransform(AimMesh[HandR]) * Mesh[HandR];
			FTransform A = Mesh[Upper], B = Mesh[Lower], C = Mesh[HandL];
			const FVector Reach = FMath::Lerp(C.GetLocation(), Goal.GetLocation(), L);
			AnimationCore::SolveTwoBoneIK(A, B, C, B.GetLocation(), Reach, false, 1.0, 1.0);
			C.SetRotation(FQuat::Slerp(C.GetRotation(), Goal.GetRotation(), L).GetNormalized());
			Local[Upper] = A.GetRelativeTransform(Mesh[Ref.GetParentIndex(Upper)]);
			Local[Lower] = B.GetRelativeTransform(A);
			Local[HandL] = C.GetRelativeTransform(B);
		}

		for (const FCompactPoseBoneIndex I : Output.Pose.ForEachBoneIndex())
		{
			Output.Pose[I] = Local[Bones.MakeMeshPoseIndex(I).GetInt()];
		}
		Output.Pose.NormalizeRotations();
		return true;
	}
};
}

FAnimInstanceProxy* UPGAimAnimInstance::CreateAnimInstanceProxy() { return new FPGAimProxy(this); }
void UPGAimAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) { delete InProxy; }

UPGAimMeshComponent::UPGAimMeshComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
}

void UPGAimMeshComponent::TakeOver(ACharacter* Character)
{
	USkeletalMeshComponent* Old = Character ? Character->GetMesh() : nullptr;
	if (!Old || Old == this || Source.Get() == Old) { return; }
	Source = Old;

	const auto Hanging = Old->GetAttachChildren();     // auto without & = a copy: the loop changes the list
	if (!IsRegistered()) { RegisterComponent(); }
	AttachToComponent(Old, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	SetSkeletalMeshAsset(Old->GetSkeletalMeshAsset());
	for (int32 I = 0; I < Old->GetNumMaterials(); ++I) { SetMaterial(I, Old->GetMaterial(I)); }
	SetDisablePostProcessBlueprint(true);                                  // the source has already run it
	SetAnimInstanceClass(UPGAimAnimInstance::StaticClass());
	AddTickPrerequisiteComponent(Old);

	Old->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	bool bSoldier = false;
	for (USceneComponent* Child : Hanging)
	{
		if (!Child || Child == this) { continue; }
		const bool bBody = Child->IsA<USkeletalMeshComponent>();           // a retargeted soldier copies its parent
		const bool bInHand = Child->GetAttachSocketName() == TEXT("hand_r") || Child->GetName().StartsWith(TEXT("PG_"));
		if (!bBody && !bInHand) { continue; }
		Child->AttachToComponent(this, FAttachmentTransformRules::KeepRelativeTransform, Child->GetAttachSocketName());
		if (bBody) { Child->AddTickPrerequisiteComponent(this); bSoldier = true; }
	}
	Old->SetVisibility(false, false);
	SetVisibility(!bSoldier, false);
}

void UPGAimMeshComponent::Kick(float Strength) { RecoilSpeed += 55.f * Strength; }   // peaks near 1 after 0.05 s

void UPGAimMeshComponent::PlayReload(float Seconds)
{
	if (ReloadAnim && Seconds > 0.f) { ReloadLeft = ReloadLength = Seconds; }
}

void UPGAimMeshComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	const APawn* Pawn = Cast<APawn>(GetOwner());
	UPGAimAnimInstance* Anim = Cast<UPGAimAnimInstance>(GetAnimInstance());
	if (Source.IsValid() && Pawn && Anim)
	{
		ReloadLeft = FMath::Max(0.f, ReloadLeft - DeltaTime);
		const bool bReloading = ReloadLeft > 0.f;
		Aim = FMath::FInterpTo(Aim, bAiming || bReloading ? 1.f : 0.f, DeltaTime, RaiseSpeed);
		LeftHand = FMath::FInterpTo(LeftHand, bReloading ? 0.f : 1.f, DeltaTime, 16.f);

		// Critically damped spring in small steps, so that recoil is the same at 30 and 120 pictures a second.
		constexpr float W = 20.f;
		for (float Left = FMath::Min(DeltaTime, 0.1f); Left > 0.f; Left -= 0.004f)
		{
			const float Dt = FMath::Min(Left, 0.004f);
			RecoilSpeed += (-W * W * Recoil - 2.f * W * RecoilSpeed) * Dt;
			Recoil += RecoilSpeed * Dt;
		}

		FPGAimState& S = Anim->State;
		S.Body = Source->GetComponentSpaceTransforms();
		// Camera direction seen from the mesh, less the quarter turn between mesh and actor. Not past the shoulders.
		const FQuat MeshAhead = FRotator(0.0, 90.0, 0.0).Quaternion();
		FRotator Look = (MeshAhead.Inverse() * GetComponentQuat().Inverse() * Pawn->GetControlRotation().Quaternion()).Rotator();
		Look.Yaw = FMath::Clamp(FRotator::NormalizeAxis(Look.Yaw), -70.0, 70.0);
		Look.Pitch = FMath::Clamp(FRotator::NormalizeAxis(Look.Pitch), -60.0, 60.0);
		Look.Roll = 0.0;
		S.Turn = MeshAhead * Look.Quaternion() * MeshAhead.Inverse();
		S.Aim = Aim;
		S.LeftHand = LeftHand;
		S.KickDegrees = Recoil * KickDegreesPerShot;
		S.KickBack = Recoil * KickBackPerShot;
		S.Pose = bReloading ? ReloadAnim.Get() : AimPose.Get();
		S.PoseTime = bReloading ? (1.f - ReloadLeft / ReloadLength) * ReloadAnim->GetPlayLength() : 0.f;
	}
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
}
