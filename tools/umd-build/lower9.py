def apply(edit):
    edit('ShaderParse.c','''   if (opcode_is_extended) {
      /* NOTE: DECODE_IS_D3D10_SB_OPCODE_DOUBLE_EXTENDED is broken.
       */
      assert(!((*curr & D3D10_SB_OPERAND_DOUBLE_EXTENDED_MASK) >> D3D10_SB_OPERAND_DOUBLE_EXTENDED_SHIFT));''','''   while (opcode_is_extended) {
      if (curr >= parser->curr + length) return false;
      opcode_is_extended = DECODE_IS_D3D10_SB_OPCODE_EXTENDED(*curr);''')
    edit('ShaderParse.c','      case D3D10_SB_EXTENDED_OPCODE_EMPTY:', '''      case D3D11_SB_EXTENDED_OPCODE_RESOURCE_DIM:
      case D3D11_SB_EXTENDED_OPCODE_RESOURCE_RETURN_TYPE:
      case D3D10_SB_EXTENDED_OPCODE_EMPTY:''')
    # This source tree's tgsi_to_nir only accepts combined texture units.
    # Keep the resource at its D3D slot. Select the matching sampler on bind.
    edit('ShaderParse.h','struct Shader_cs_info {','struct Shader_cs_info {\n   unsigned char ps_sampler[32];')
    edit('State.h','struct Shader\n{','struct Shader\n{\n   unsigned char ps_sampler[32];')
    edit('State.h','   Shader *bound_vs;', '   Shader *bound_vs;\n   unsigned char active_ps_sampler[32];')
    edit('State.h','   unsigned char active_ps_sampler[32];','''   unsigned char active_ps_sampler[32];
   void *default_ps_sampler;''')
    edit('Device.cpp','   pipe->destroy(pipe);','''   if (pDevice->default_ps_sampler) {
      void *empty[PIPE_MAX_SAMPLERS] = {};
      pipe->bind_sampler_states(pipe, MESA_SHADER_FRAGMENT, 0, PIPE_MAX_SAMPLERS, empty);
      pipe->delete_sampler_state(pipe, pDevice->default_ps_sampler);
      pDevice->default_ps_sampler = NULL;
   }
   pipe->destroy(pipe);''')
    edit('Shader.cpp','static void\nSetSamplers(','''static bool
BindPixelSamplers(Device *dev)
{
   static_assert(PIPE_MAX_SAMPLERS <= 32, "PS slot count");
   // Texture.Load does not require a D3D sampler, but Zink emits a
   // combined image/sampler descriptor. Turnip must receive a valid sampler.
   if (!dev->default_ps_sampler) {
      struct pipe_sampler_state def = {};
      def.wrap_s = def.wrap_t = def.wrap_r = PIPE_TEX_WRAP_CLAMP_TO_EDGE;
      def.min_img_filter = def.mag_img_filter = PIPE_TEX_FILTER_LINEAR;
      def.min_mip_filter = PIPE_TEX_MIPFILTER_LINEAR;
      def.max_lod = 1000.0f;
      dev->default_ps_sampler = dev->pipe->create_sampler_state(dev->pipe, &def);
      if (!dev->default_ps_sampler) return false;
   }
   void *states[PIPE_MAX_SAMPLERS] = {};
   for (unsigned t = 0; t < PIPE_MAX_SAMPLERS; ++t) {
      unsigned s = dev->active_ps_sampler[t];
      states[t] = dev->samplers[MESA_SHADER_FRAGMENT][s ? s - 1 : t];
      if (!states[t]) states[t] = dev->default_ps_sampler;
   }
   dev->pipe->bind_sampler_states(dev->pipe, MESA_SHADER_FRAGMENT, 0, PIPE_MAX_SAMPLERS, states);
   return true;
}

static void
SetSamplers(''')
    edit('Shader.cpp','   pipe->bind_sampler_states(pipe, shader_type, 0, PIPE_MAX_SAMPLERS, samplers);','''   if (shader_type == MESA_SHADER_FRAGMENT) {
      if (!BindPixelSamplers(pDevice)) SetError(hDevice, E_OUTOFMEMORY);
   } else
      pipe->bind_sampler_states(pipe, shader_type, 0, PIPE_MAX_SAMPLERS, samplers);''')
    edit('Shader.cpp','   pDevice->bound_fs_handle = state;', '''   if (hShader.pDrvPrivate && state != pDevice->empty_fs)
      memcpy(pDevice->active_ps_sampler, CastShader(hShader)->ps_sampler, sizeof pDevice->active_ps_sampler);
   else
      memset(pDevice->active_ps_sampler, 0, sizeof pDevice->active_ps_sampler);
   if (!BindPixelSamplers(pDevice)) { SetError(hDevice, E_OUTOFMEMORY); return; }
   pDevice->bound_fs_handle = state;''')
    ps_line='   pShader->state.tokens = Shader_tgsi_translate_ex(pShaderCode, pShader->output_mapping, &ps);'
    edit('Shader.cpp',ps_line,ps_line+'\n   memcpy(pShader->ps_sampler, ps.ps_sampler, sizeof ps.ps_sampler);')
    fail='''   if (!pShader->state.tokens) {
      pShader->handle = NULL;
      SetError(hDevice, DXGI_DDI_ERR_UNSUPPORTED);
      return;
   }
'''
    for stage in ('vs','fs'):
        line=f'   pShader->handle = pipe->create_{stage}_state(pipe, &pShader->state);'
        edit('Shader.cpp',line,fail+line)
    line='   pShader->state.tokens = Shader_tgsi_translate(pShaderCode, pShader->output_mapping);'
    edit('Shader.cpp',line,line+'\n'+fail)
    line='   pShader->output_resolved = (pShader->state.tokens != NULL);'
    edit('Shader.cpp',line,fail.replace('if (!pShader','if (pData->pShaderCode && !pShader')+line)
    t='ShaderTGSI.c'
    edit(t,'struct Shader_xlate {','struct Shader_xlate {\n   bool invalid_pair;')
    edit(t,'static void\nsample_ureg_emit(struct ureg_program *ureg,','''static void
elish_log_invalid_pair(unsigned stage, unsigned op, unsigned t, unsigned s, unsigned prior, unsigned target)
{
   static unsigned invalid_logged;
   if (invalid_logged < 32) {
      invalid_logged++;
      DebugPrintf("elishumd: lower9 invalid_pair stage=%u op=%u t=%u s=%u prior=%u target=%u\\n",
                  stage, op, t, s, prior, target);
   }
}

static void
sample_ureg_emit(struct Shader_xlate *ctx, struct ureg_program *ureg,''')
    for name in ('SAMPLE','SAMPLE_I','SAMPLE_C','SAMPLE_C_LZ','SAMPLE_B','SAMPLE_L','SAMPLE_D'):
        key='sample_ureg_emit(ureg, TGSI_OPCODE_'+name+','
        edit(t,key,key.replace('(ureg,','(&sx, ureg,'))
    edit(t,'''   ureg_tex_insn(ureg,
                 tgsi_opcode,
                 &dst, 1,
                 TGSI_TEXTURE_UNKNOWN,
                 &texoffsets, num_offsets,
                 src, num_src);''','''   unsigned t = opcode->src[1].base.index[0].imm;
   bool load = tgsi_opcode == TGSI_OPCODE_SAMPLE_I;
   unsigned s = load ? t : opcode->src[2].base.index[0].imm;
   if (t >= SHADER_MAX_SAMPLERS || s >= SHADER_MAX_SAMPLERS || t >= 32 ||
       opcode->src[1].base.index[0].index_rep != D3D10_SB_OPERAND_INDEX_IMMEDIATE32 ||
       (!load && opcode->src[2].base.index[0].index_rep != D3D10_SB_OPERAND_INDEX_IMMEDIATE32)) {
      elish_log_invalid_pair(ctx->shader_type, tgsi_opcode, t, s, 0,
                             t < SHADER_MAX_SAMPLERS ? ctx->resources[t].target : 0);
      ctx->invalid_pair = true;
      return;
   }
   if (!load) {
      if (ctx->shader_type == D3D10_SB_PIXEL_SHADER && ctx->info) {
         unsigned prior = ctx->info->ps_sampler[t];
         if (prior && prior != s+1) {
            elish_log_invalid_pair(ctx->shader_type, tgsi_opcode, t, s, prior, ctx->resources[t].target);
            ctx->invalid_pair = true;
            return;
         }
         ctx->info->ps_sampler[t] = s+1;
      } else if (t != s) {
         elish_log_invalid_pair(ctx->shader_type, tgsi_opcode, t, s, 0, ctx->resources[t].target);
         ctx->invalid_pair = true;
         return;
      }
   }
   unsigned target = ctx->resources[t].target;
   struct ureg_src combined = ureg_DECL_sampler(ureg, t);
   struct ureg_src args[4] = { src[0], combined };
   unsigned n = 2, op = TGSI_OPCODE_TEX;
   struct ureg_dst coord = {0};
   bool packed = false;
   switch (tgsi_opcode) {
   case TGSI_OPCODE_SAMPLE: break;
   case TGSI_OPCODE_SAMPLE_I: op = TGSI_OPCODE_TXF; break;
   case TGSI_OPCODE_SAMPLE_D:
      op = TGSI_OPCODE_TXD; n = 4;
      args[1] = src[3]; args[2] = src[4]; args[3] = combined;
      break;
   case TGSI_OPCODE_SAMPLE_L:
   case TGSI_OPCODE_SAMPLE_B:
      op = tgsi_opcode == TGSI_OPCODE_SAMPLE_L ? TGSI_OPCODE_TXL : TGSI_OPCODE_TXB;
      packed = true;
      coord = ureg_DECL_temporary(ureg);
      ureg_MOV(ureg, ureg_writemask(coord,TGSI_WRITEMASK_XYZ), src[0]);
      ureg_MOV(ureg, ureg_writemask(coord,TGSI_WRITEMASK_W), ureg_scalar(src[3],0));
      args[0] = ureg_src(coord);
      break;
   case TGSI_OPCODE_SAMPLE_C:
   case TGSI_OPCODE_SAMPLE_C_LZ:
      if (target != TGSI_TEXTURE_2D) {
         elish_log_invalid_pair(ctx->shader_type, tgsi_opcode, t, s, 0, target);
         ctx->invalid_pair = true;
         return;
      }
      target = TGSI_TEXTURE_SHADOW2D;
      packed = true;
      coord = ureg_DECL_temporary(ureg);
      ureg_MOV(ureg, ureg_writemask(coord,TGSI_WRITEMASK_XY), src[0]);
      ureg_MOV(ureg, ureg_writemask(coord,TGSI_WRITEMASK_Z), ureg_scalar(src[3],0));
      if (tgsi_opcode == TGSI_OPCODE_SAMPLE_C_LZ) {
         op = TGSI_OPCODE_TXL;
         ureg_MOV(ureg, ureg_writemask(coord,TGSI_WRITEMASK_W), ureg_imm1f(ureg,0));
      }
      args[0] = ureg_src(coord);
      break;
   default:
      elish_log_invalid_pair(ctx->shader_type, tgsi_opcode, t, s, 0, target);
      ctx->invalid_pair = true;
      return;
   }
   struct ureg_dst tmp = ureg_DECL_temporary(ureg);
   ureg_tex_insn(ureg, op, &tmp, 1, target, &texoffsets, num_offsets, args, n);
   ureg_MOV(ureg, dst, ureg_swizzle(ureg_src(tmp), src[1].SwizzleX, src[1].SwizzleY,
                                    src[1].SwizzleZ, src[1].SwizzleW));
   ureg_release_temporary(ureg, tmp);
   if (packed) ureg_release_temporary(ureg, coord);''')
    edit(t,'''            ureg_SVIEWINFO(ureg, r0,
                           translate_src_operand(&sx, &opcode.src[0], OF_UINT),
                           tsrc);''','''            unsigned unit = opcode.src[1].base.index[0].imm;
            if (unit >= SHADER_MAX_SAMPLERS) {
               elish_log_invalid_pair(sx.shader_type, TGSI_OPCODE_TXQ, unit, 0, 0, 0);
               sx.invalid_pair = true;
               break;
            }
            ureg_TXQ(ureg, r0, sx.resources[unit].target,
                     translate_src_operand(&sx, &opcode.src[0], OF_UINT),
                     ureg_DECL_sampler(ureg, unit));''')
    edit(t,'   tokens = ureg_get_tokens(ureg, &nr_tokens);','''   if (sx.invalid_pair) {
      ureg_destroy(ureg);
      return NULL;
   }
   tokens = ureg_get_tokens(ureg, &nr_tokens);''')
