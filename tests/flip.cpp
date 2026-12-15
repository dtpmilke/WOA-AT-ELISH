#include "../gpu-mesa/mesa-26.2.7/src/gallium/frontends/d3d10umd/ElishFlipRecovery.h"
#include <cassert>
#include <cstdio>

struct Reply { unsigned front, pending, waited_us; };
struct Step { unsigned command; Reply reply; int status = 0; };
constexpr unsigned wait = ~0u;

template<unsigned N>
void check(bool expected, const Step (&steps)[N])
{
   unsigned i = 0;
   auto escape = [&](unsigned command, unsigned us, Reply *r) {
      assert(i < N && steps[i].command == command);
      assert(us == (command == wait ? 20000u : 0u));
      *r = steps[i].reply;
      return steps[i++].status;
   };
   const bool ready = ElishRecoverFront0<Reply>(wait, escape);
   assert(ready == expected && i == N);
}

int main()
{
   check(true, {{wait,{0,0,0}}});
   check(true, {{wait,{1,0,25}}, {0,{0,1,0}}, {wait,{0,0,100}}});
   check(false, {{wait,{0,0,0},-1}});
   check(false, {{wait,{1,1,0}}});
   check(false, {{wait,{0,0,~0u}}});
   check(false, {{wait,{2,0,0}}});
   check(false, {{wait,{1,0,0}}, {0,{},-1}});
   check(false, {{wait,{1,0,0}}, {0,{0,1,~0u}}});
   check(false, {{wait,{1,0,0}}, {0,{0,1,0}}, {wait,{0,1,0}}});
   check(false, {{wait,{1,0,0}}, {0,{0,1,0}}, {wait,{1,0,0}}});
   check(false, {{wait,{1,0,0}}, {0,{0,1,0}}, {wait,{0,0,0},-1}});

   unsigned rot = 2u;
   assert(ElishFbDimsFit(1600u, 2560u, 1600u, 2560u, rot, 0, &rot) && rot == 1u);
   rot = 2u;
   assert(ElishFbDimsFit(2560u, 1600u, 1600u, 2560u, rot, 1, &rot) && rot == 2u);
   rot = 4u;
   assert(ElishFbDimsFit(2560u, 1600u, 1600u, 2560u, rot, 0, &rot) && rot == 4u);
   rot = 2u;
   assert(!ElishFbDimsFit(2560u, 1600u, 1600u, 2560u, rot, -1, &rot) && rot == 2u);
   rot = 1u;
   assert(!ElishFbDimsFit(2560u, 1600u, 1600u, 2560u, rot, 1, &rot) && rot == 1u);
   rot = 2u;
   assert(!ElishFbDimsFit(1024u, 1024u, 1600u, 2560u, rot, 1, &rot) && rot == 2u);
   assert(!ElishFbDimsFit(1600u, 2560u, 0u, 2560u, rot, 1, &rot));

   assert(ElishFwIdleOk(false, 0));
   assert(!ElishFwIdleOk(true, 0));
   assert(!ElishFwIdleOk(false, 1));
   assert(!ElishFwIdleOk(false, 2));
   assert(!ElishFwIdleOk(true, 2));

   assert(ElishDbClassify(true, 0, true, 0) == ELISH_DB_OK);
   assert(ElishDbClassify(true, 0, false, 0) == ELISH_DB_TRANSIENT);
   assert(ElishDbClassify(false, 0, true, 0) == ELISH_DB_DISABLE);
   assert(ElishDbClassify(true, -1, true, 0) == ELISH_DB_DISABLE);
   assert(ElishDbClassify(true, 0, true, -1) == ELISH_DB_DISABLE);
   assert(ElishDbClassify(false, 0, false, 0) == ELISH_DB_DISABLE);

   puts("29 flip recovery, fbblit fit, worker idle, and db classify cases passed");
}
