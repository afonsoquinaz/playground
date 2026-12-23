// NOT COMPILED, NOT TESTED. Written without Unreal at hand; see mac_join/README.md.
//
// The visible body. The Game Animation Sample keeps moving its own (now hidden) mesh. This copy takes
// that pose every frame and adds what the sample does not have: arms that rise to where the camera
// looks, fingers on the grip, recoil, the left hand on the weapon, and the reload.
// The sample's animation blueprint is not edited.
#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Components/SkeletalMeshComponent.h"
#include "PGAimMeshComponent.generated.h"

class UAnimSequence;
class ACharacter;

/** Everything the pose needs, copied on the game thread before the animation thread runs. */
struct FPGAimState
{
	TArray<FTransform> Body;         // component space, one per mesh bone
	FQuat Turn = FQuat::Identity;    // from "straight ahead" to where the camera looks, in mesh space
	float Aim = 0.f;                 // 0 arms as the sample has them, 1 arms on target
	float LeftHand = 0.f;            // 1 left hand locked to the weapon
	float KickDegrees = 0.f;
	float KickBack = 0.f;            // cm
	float PoseTime = 0.f;
	const UAnimSequence* Pose = nullptr;   // two-hand aim, or the reload while it plays
};

UCLASS(Transient, NotBlueprintable)
class UPGAimAnimInstance : public UAnimInstance
{
	GENERATED_BODY()
public:
	FPGAimState State;
protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;
};

UCLASS(ClassGroup = Playground, meta = (BlueprintSpawnableComponent))
class UPGAimMeshComponent : public USkeletalMeshComponent
{
	GENERATED_BODY()
public:
	UPGAimMeshComponent();

	/** Call once after the character exists: hides its mesh and shows this one in the same place.
	 *  Meshes that hang on the old one (the pistol, a retargeted soldier) are moved over. */
	UFUNCTION(BlueprintCallable, Category = "Playground") void TakeOver(ACharacter* Character);

	UFUNCTION(BlueprintCallable, Category = "Playground") void SetAiming(bool bOn) { bAiming = bOn; }
	/** Call on every shot. */
	UFUNCTION(BlueprintCallable, Category = "Playground") void Kick(float Strength = 1.f);
	/** Plays the reload over the given time, so that it always matches the weapon's own reload time. */
	UFUNCTION(BlueprintCallable, Category = "Playground") void PlayReload(float Seconds);

	/** Epic's template set: MF_Pistol_Idle_ADS and MM_Pistol_Reload (tools/pg2_get_pistol_anims.sh). */
	UPROPERTY(EditAnywhere, Category = "Playground") TObjectPtr<UAnimSequence> AimPose;
	UPROPERTY(EditAnywhere, Category = "Playground") TObjectPtr<UAnimSequence> ReloadAnim;
	UPROPERTY(EditAnywhere, Category = "Playground") float RaiseSpeed = 14.f;      // about 0.2 s to come up
	UPROPERTY(EditAnywhere, Category = "Playground") float KickDegreesPerShot = 5.f;
	UPROPERTY(EditAnywhere, Category = "Playground") float KickBackPerShot = 1.6f;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:
	TWeakObjectPtr<USkeletalMeshComponent> Source;
	bool bAiming = false;
	float Aim = 0.f, LeftHand = 0.f;
	float Recoil = 0.f, RecoilSpeed = 0.f;     // damped spring, 1 = one full shot
	float ReloadLeft = 0.f, ReloadLength = 1.f;
};
