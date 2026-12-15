#include "../gpu-mesa/mesa-26.2.7/src/gallium/frontends/d3d10umd/ElishGdiScan.h"
#include <cassert>
#include <cstdio>
#include <vector>
#include <chrono>

static void check(unsigned w, unsigned h, bool expectPool)
{
   const unsigned pitch = (w * 4 + 255) & ~255u;
   std::vector<uint32_t> pixels((size_t)h * pitch / 4);
   for (size_t i = 0; i < pixels.size(); ++i)
      pixels[i] = uint32_t(i * 2654435761u);
   const auto *base = reinterpret_cast<const uint8_t *>(pixels.data());
   std::vector<uint32_t> before(h), reference(h), output(h+2, 1234567);
   assert(!ElishScanRows(base,w,h,pitch,before.data(),false));
   const unsigned stride = pitch + 32;
   std::vector<uint8_t> dst(size_t(stride)*h, 0xab);
   ElishScanRows(base,w,h,pitch,reference.data(),true,dst.data(),stride);
   assert(before == reference);
   for (unsigned y=0; y<h; ++y) {
      auto row = dst.data()+size_t(y)*stride;
      assert(!memcmp(row, base+size_t(y)*pitch, 4*w));
      for (unsigned i=4*w; i<stride; ++i)
         assert(row[i]==0xab);
   }
   std::vector<uint16_t> masks((h+15)/16+1,0xffff);
   const unsigned edits[] = {0,1,15,16,17,h/2,h-2,h-1};
   for (unsigned y : edits) {
      const size_t end = size_t(y) * (pitch / 4) + w - 1;
      pixels[end] ^= 0x80000000u;
      reference = before;
      ElishScanRows(base,w,h,pitch,reference.data(),true,nullptr,0,masks.data());
      for (unsigned block=0; block<(h+15)/16; ++block)
         assert(masks[block]==(block==y/16 ? 1u<<(y%16) : 0u));
      assert(masks.back()==0xffff);
      ElishScanRows(base,w,h,pitch,reference.data(),false,nullptr,0,masks.data());
      for (unsigned block=0; block<(h+15)/16; ++block)
         assert(!masks[block]);
      for (unsigned i=0; i<h; ++i)
         reference[i]=ElishRowHash(base+size_t(i)*pitch,w);
      assert(ElishScanRows(base,w,h,pitch,output.data()+1,true)==expectPool);
      for (unsigned i=0; i<h; ++i) {
         assert(output[i+1]==reference[i]);
         assert((output[i+1]!=before[i])==(i==y));
      }
      assert(output.front()==1234567 && output.back()==1234567);
      pixels[end] ^= 0x80000000u;
   }
   if (pitch > 4*w)
      pixels[w] ^= ~0u;
   for (bool parallel : {false,true}) {
      auto start = std::chrono::steady_clock::now();
      for (unsigned run=0; run<24; ++run) {
         std::fill(reference.begin(),reference.end(),0);
         ElishScanRows(base,w,h,pitch,reference.data(),parallel);
         assert(reference==before);
      }
      double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count()/24;
      std::printf("%ux%u pool=%u %.3f ms\n",w,h,unsigned(parallel && expectPool),ms);
   }
}

int main()
{
   check(17,129,false);
   check(1024,255,false);
   check(1024,256,true);
   check(1024,511,true);
   check(79,4096,true);
   check(1024,512,true);
   assert(ElishGdiHelpers(1024,255)==0);
   assert(ElishGdiHelpers(1024,256)==1);
   assert(ElishGdiHelpers(1024,511)==1);
   assert(ElishGdiHelpers(1024,512)==3);
   assert(ElishGdiHelpers(1024,768)==3);
   check(1024,768,true);
   check(1360,760,true);
   check(1025,1025,true);
   check(2560,1600,true);
   check(1600,2560,true);
   std::puts("PASS serial/parallel hashes, padding, alpha, edge rows and repeated unchanged frames");
}
