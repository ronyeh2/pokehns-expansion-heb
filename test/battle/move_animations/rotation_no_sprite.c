#include "global.h"
#include "battle.h"
#include "battle_anim.h"
#include "main.h"
#include "sprite.h"
#include "task.h"
#include "test/test.h"

void AnimTask_RotateMonSpriteToSide(u8 taskId);
void AnimTask_RotateMonToSideAndRestore(u8 taskId);
void AnimTask_RotateVertically(u8 taskId);

// A battler with no sprite gets SPRITE_NONE from GetAnimBattlerSpriteId.
// gSprites[SPRITE_NONE] is past the end of gSprites, so the tasks must not touch it.
TEST("Rotation animation tasks end at once for a battler with no sprite")
{
    TaskFunc func = NULL;
    u32 battlerArg = 0;
    u8 before[sizeof(struct Sprite)];
    u8 *const pastEnd = (u8 *)((uintptr_t)gSprites + SPRITE_NONE * sizeof(struct Sprite));
    const u32 battler = 1;
    u8 position = gBattlerPositions[battler];
    u32 taskId;

    PARAMETRIZE { func = AnimTask_RotateMonSpriteToSide; battlerArg = 2; }
    PARAMETRIZE { func = AnimTask_RotateMonToSideAndRestore; battlerArg = 2; }
    PARAMETRIZE { func = AnimTask_RotateVertically; battlerArg = 0; }

    gMain.inBattle = TRUE;
    gBattleAnimAttacker = gBattleAnimTarget = battler;
    gBattlerPositions[battler] = B_POSITION_ABSENT;
    gBattleAnimArgs[0] = 8;
    gBattleAnimArgs[1] = -256;
    gBattleAnimArgs[2] = 0;
    gBattleAnimArgs[3] = 0;
    gBattleAnimArgs[battlerArg] = ANIM_ATTACKER;
    memcpy(before, pastEnd, sizeof(before));
    gAnimVisualTaskCount = 1;

    taskId = CreateTask(func, 2);
    func(taskId);

    EXPECT(memcmp(before, pastEnd, sizeof(before)) == 0);
    EXPECT_EQ(gAnimVisualTaskCount, 0);
    EXPECT(!gTasks[taskId].isActive);
    gBattlerPositions[battler] = position;
    gMain.inBattle = FALSE;
}
