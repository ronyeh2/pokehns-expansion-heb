#include "global.h"
#include "battle.h"
#include "battle_anim.h"
#include "main.h"
#include "sprite.h"
#include "task.h"
#include "test/test.h"

void AnimTask_ShrinkTargetCopy(u8 taskId);

// Mimic and Me First shrink a copy of the target. GetAnimBattlerSpriteId gives SPRITE_NONE for a
// target with no sprite and for a target with no partner, as in every singles battle.
// gSprites[SPRITE_NONE] is past the end of gSprites, so the task must not touch it.
TEST("Mimic's shrink task ends at once for a target with no sprite")
{
    u8 before[sizeof(struct Sprite)];
    u8 *const pastEnd = (u8 *)((uintptr_t)gSprites + SPRITE_NONE * sizeof(struct Sprite));
    const u32 battler = 1;
    u8 position = gBattlerPositions[battler];
    u32 taskId;

    gMain.inBattle = TRUE;
    gBattleAnimAttacker = 0;
    gBattleAnimTarget = battler;
    gBattlerPositions[battler] = B_POSITION_ABSENT;
    gBattleAnimArgs[0] = 128;
    gBattleAnimArgs[1] = 24;
    memcpy(before, pastEnd, sizeof(before));
    gAnimVisualTaskCount = 1;

    taskId = CreateTask(AnimTask_ShrinkTargetCopy, 5);
    AnimTask_ShrinkTargetCopy(taskId);

    EXPECT(memcmp(before, pastEnd, sizeof(before)) == 0);
    EXPECT_EQ(gAnimVisualTaskCount, 0);
    EXPECT(!gTasks[taskId].isActive);
    gBattlerPositions[battler] = position;
    gMain.inBattle = FALSE;
}

TEST("Mimic's shrink task leaves the memory past gSprites alone when the target has no partner")
{
    u8 before[sizeof(struct Sprite)];
    u8 *const pastEnd = (u8 *)((uintptr_t)gSprites + SPRITE_NONE * sizeof(struct Sprite));
    const u32 target = 1;
    const u32 targetSpriteId = 0;
    u8 spriteIdBefore = gBattlerSpriteIds[target];
    struct Sprite targetBefore = gSprites[targetSpriteId];
    u32 taskId;

    // Contest mode gives the target a sprite and its partner none without setting up a battle.
    gMain.inBattle = FALSE;
    gBattleAnimAttacker = 0;
    gBattleAnimTarget = target;
    gBattlerSpriteIds[target] = targetSpriteId;
    gSprites[targetSpriteId].invisible = FALSE;
    gBattleAnimArgs[0] = 128;
    gBattleAnimArgs[1] = 24;
    memcpy(before, pastEnd, sizeof(before));
    gAnimVisualTaskCount = 1;

    taskId = CreateTask(AnimTask_ShrinkTargetCopy, 5);
    AnimTask_ShrinkTargetCopy(taskId);

    EXPECT(memcmp(before, pastEnd, sizeof(before)) == 0);
    DestroyTask(taskId);
    gAnimVisualTaskCount = 0;
    gSprites[targetSpriteId] = targetBefore;
    gBattlerSpriteIds[target] = spriteIdBefore;
}
