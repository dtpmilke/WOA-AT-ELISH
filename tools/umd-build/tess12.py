"""Patch vanilla Mesa 26.2.7 tgsi_to_nir.c with TCS/TES and GS support.

Derived from the missing D3D11 Hull/Domain shader lowering in ShaderTGSI.c and
verified against release-1213/umd/elishumd_arm64.dll.
"""


def _replace_once(text: str, target: str, replacement: str, label: str) -> str:
    n = text.count(target)
    assert n == 1, f"tess12 anchor mismatch ({n} matches) for: {label}"
    return text.replace(target, replacement, 1)


def apply_tess(text: str) -> str:
    # 1. Track per-vertex input/output variables in ttn_compile.
    text = _replace_once(
        text,
        """   nir_variable **inputs;
   nir_variable **outputs;""",
        """   nir_variable **inputs;
   nir_variable **outputs;
   bool *input_per_vertex;
   bool *output_per_vertex;""",
        "ttn_compile per_vertex arrays",
    )

    # 2. Map TGSI_SEMANTIC_PATCH to VARYING_SLOT_PATCH0 + index.
    text = _replace_once(
        text,
        """   case TGSI_SEMANTIC_TESSINNER:
      return VARYING_SLOT_TESS_LEVEL_INNER;
   case TGSI_SEMANTIC_TESSOUTER:
      return VARYING_SLOT_TESS_LEVEL_OUTER;""",
        """   case TGSI_SEMANTIC_TESSINNER:
      return VARYING_SLOT_TESS_LEVEL_INNER;
   case TGSI_SEMANTIC_TESSOUTER:
      return VARYING_SLOT_TESS_LEVEL_OUTER;
   case TGSI_SEMANTIC_PATCH:
      return VARYING_SLOT_PATCH0 + index;""",
        "tgsi_varying_semantic_to_slot PATCH",
    )

    # 3. Declarations: support GS/TCS/TES inputs, per-vertex arrays, patch vars, and tess levels.
    text = _replace_once(
        text,
        """            } else {
               assert(!decl->Declaration.Semantic);
               var->data.location = VERT_ATTRIB_GENERIC0 + idx;
            }
            var->data.index = 0;
            var->data.interpolation =
               ttn_translate_interp_mode(decl->Interp.Interpolate);

            c->inputs[idx] = var;

            for (int i = 0; i < array_size; i++)
               b->shader->info.inputs_read |= 1ull << (var->data.location + i);""",
        """            } else if (c->scan->processor == MESA_SHADER_VERTEX) {
               assert(!decl->Declaration.Semantic);
               var->data.location = VERT_ATTRIB_GENERIC0 + idx;
            } else {
               var->data.location =
                  tgsi_varying_semantic_to_slot(decl->Semantic.Name,
                                                decl->Semantic.Index);
               var->data.patch =
                  decl->Semantic.Name == TGSI_SEMANTIC_PATCH ||
                  decl->Semantic.Name == TGSI_SEMANTIC_TESSOUTER ||
                  decl->Semantic.Name == TGSI_SEMANTIC_TESSINNER;
               if (!var->data.patch &&
                   (c->scan->processor == MESA_SHADER_GEOMETRY ||
                    c->scan->processor == MESA_SHADER_TESS_CTRL ||
                    c->scan->processor == MESA_SHADER_TESS_EVAL)) {
                  unsigned vtx_len = 32;
                  if (c->scan->processor == MESA_SHADER_GEOMETRY) {
                     vtx_len = mesa_vertices_per_prim(
                        c->scan->properties[TGSI_PROPERTY_GS_INPUT_PRIM]);
                     if (!vtx_len)
                        vtx_len = 3;
                  }
                  if (b->shader->options->compact_arrays &&
                      var->data.location == VARYING_SLOT_CLIP_DIST0) {
                     if (!b->shader->info.clip_distance_array_size)
                        b->shader->info.clip_distance_array_size = 4;
                     var->data.compact = true;
                     var->type = glsl_array_type(
                        glsl_array_type(glsl_float_type(),
                                        b->shader->info.clip_distance_array_size,
                                        sizeof(float)),
                        vtx_len, 0);
                  } else {
                     var->type = glsl_array_type(glsl_vec4_type(), vtx_len, 0);
                  }
                  c->input_per_vertex[idx] = true;
               }
            }
            var->data.index = 0;
            var->data.interpolation =
               ttn_translate_interp_mode(decl->Interp.Interpolate);

            c->inputs[idx] = var;

            if (var->data.patch && var->data.location >= VARYING_SLOT_PATCH0) {
               b->shader->info.patch_inputs_read |=
                  BITFIELD_BIT(var->data.location - VARYING_SLOT_PATCH0);
            } else if (var->data.location < 64) {
               for (int j = 0; j < array_size; j++) {
                  if (var->data.location + j < 64)
                     b->shader->info.inputs_read |= 1ull << (var->data.location + j);
               }
            }""",
        "TGSI_FILE_INPUT GS/TCS/TES decl",
    )

    text = _replace_once(
        text,
        """               } else if (b->shader->options->compact_arrays &&
                          var->data.location == VARYING_SLOT_CLIP_DIST0) {
                  var->type = glsl_array_type(glsl_float_type(),
                                              b->shader->info.clip_distance_array_size,
                                              sizeof(float));
                  c->clipdist = var;
               }
            }""",
        """               } else if (var->data.location == VARYING_SLOT_TESS_LEVEL_OUTER ||
                          var->data.location == VARYING_SLOT_TESS_LEVEL_INNER) {
                  unsigned n = (var->data.location == VARYING_SLOT_TESS_LEVEL_OUTER) ? 4 : 2;
                  if (b->shader->options->compact_arrays) {
                     var->type = glsl_array_type(glsl_float_type(), n, sizeof(float));
                     var->data.compact = true;
                  } else {
                     var->type = glsl_vector_type(GLSL_TYPE_FLOAT, n);
                  }
               } else if (b->shader->options->compact_arrays &&
                          var->data.location == VARYING_SLOT_CLIP_DIST0) {
                  var->type = glsl_array_type(glsl_float_type(),
                                              b->shader->info.clip_distance_array_size,
                                              sizeof(float));
                  c->clipdist = var;
               } else if (c->scan->processor == MESA_SHADER_TESS_CTRL && !var->data.patch) {
                  unsigned verts = c->scan->properties[TGSI_PROPERTY_TCS_VERTICES_OUT];
                  var->type = glsl_array_type(glsl_vec4_type(), verts > 1 ? verts : 1, 0);
                  c->output_per_vertex[idx] = true;
               }
            }""",
        "TGSI_FILE_OUTPUT tess level and TCS per-vertex output decl",
    )

    text = _replace_once(
        text,
        """            for (int i = 0; i < array_size; i++)
               b->shader->info.outputs_written |= 1ull << (var->data.location + i);""",
        """            if (var->data.location >= VARYING_SLOT_PATCH0) {
               b->shader->info.patch_outputs_written |=
                  BITFIELD_BIT(var->data.location - VARYING_SLOT_PATCH0);
            } else {
               for (int j = 0; j < array_size; j++) {
                  if (var->data.location + j < 64)
                     b->shader->info.outputs_written |= 1ull << (var->data.location + j);
               }
            }""",
        "TGSI_FILE_OUTPUT patch_outputs_written",
    )

    # 4. System values + 2D vertex indexing on INPUT and TCS OUTPUT reads.
    text = _replace_once(
        text,
        """      case TGSI_SEMANTIC_SAMPLEID:
         load = nir_load_sample_id(b);
         b->shader->info.fs.uses_sample_shading = true;
         break;
      default:
         UNREACHABLE("bad system value");""",
        """      case TGSI_SEMANTIC_SAMPLEID:
         load = nir_load_sample_id(b);
         b->shader->info.fs.uses_sample_shading = true;
         break;
      case TGSI_SEMANTIC_SAMPLEMASK:
         load = nir_load_sample_mask_in(b);
         break;
      case TGSI_SEMANTIC_INVOCATIONID:
         load = nir_load_invocation_id(b);
         break;
      case TGSI_SEMANTIC_PRIMID:
         load = nir_load_primitive_id(b);
         break;
      case TGSI_SEMANTIC_TESSCOORD:
         load = nir_load_tess_coord(b);
         break;
      case TGSI_SEMANTIC_TESSOUTER:
         load = nir_load_tess_level_outer(b);
         break;
      case TGSI_SEMANTIC_TESSINNER:
         load = nir_load_tess_level_inner(b);
         break;
      default:
         UNREACHABLE("bad system value");""",
        "TGSI_FILE_SYSTEM_VALUE tess sysvals",
    )

    text = _replace_once(
        text,
        """      } else {
         /* Indirection on input arrays isn't supported by TTN. */
         assert(!dim);
         nir_deref_instr *deref = nir_build_deref_var(&c->build,
                                                      c->inputs[index]);
         return nir_src_for_ssa(nir_load_deref(&c->build, deref));
      }""",
        """      } else {
         nir_deref_instr *deref = nir_build_deref_var(&c->build,
                                                      c->inputs[index]);
         if (c->input_per_vertex && c->input_per_vertex[index]) {
            nir_def *vtx = nir_imm_int(b, dim ? dim->Index : 0);
            if (dim && dimind)
               vtx = nir_iadd(b, vtx, ttn_src_for_indirect(c, dimind));
            deref = nir_build_deref_array(b, deref, vtx);
            if (c->inputs[index]->data.compact &&
                c->inputs[index]->data.location == VARYING_SLOT_CLIP_DIST0) {
               unsigned n = MIN2(b->shader->info.clip_distance_array_size, 4);
               nir_def *comps[4];
               for (unsigned k = 0; k < 4; k++) {
                  if (k < n) {
                     nir_deref_instr *cd = nir_build_deref_array_imm(b, deref, k);
                     comps[k] = nir_load_deref(b, cd);
                  } else {
                     comps[k] = nir_imm_float(b, 0.0f);
                  }
               }
               return nir_src_for_ssa(nir_vec4(b, comps[0], comps[1], comps[2], comps[3]));
            }
         } else {
            assert(!dim);
         }
         return nir_src_for_ssa(nir_load_deref(&c->build, deref));
      }""",
        "TGSI_FILE_INPUT 2D per-vertex deref",
    )

    text = _replace_once(
        text,
        """   case TGSI_FILE_OUTPUT:
      if (c->scan->processor == MESA_SHADER_FRAGMENT) {
         c->outputs[index]->data.fb_fetch_output = 1;
         nir_deref_instr *deref = nir_build_deref_var(&c->build,
                                                      c->outputs[index]);
         return nir_src_for_ssa(nir_load_deref(&c->build, deref));
      }
      UNREACHABLE("unsupported output read");
      break;""",
        """   case TGSI_FILE_OUTPUT:
      if (c->scan->processor == MESA_SHADER_FRAGMENT) {
         c->outputs[index]->data.fb_fetch_output = 1;
         nir_deref_instr *deref = nir_build_deref_var(&c->build,
                                                      c->outputs[index]);
         return nir_src_for_ssa(nir_load_deref(&c->build, deref));
      } else if (c->scan->processor == MESA_SHADER_TESS_CTRL) {
         nir_deref_instr *deref = nir_build_deref_var(&c->build,
                                                      c->outputs[index]);
         if (c->output_per_vertex && c->output_per_vertex[index]) {
            nir_def *vtx;
            if (dim) {
               vtx = nir_imm_int(b, dim->Index);
               if (dimind)
                  vtx = nir_iadd(b, vtx, ttn_src_for_indirect(c, dimind));
            } else {
               vtx = nir_load_invocation_id(b);
            }
            deref = nir_build_deref_array(b, deref, vtx);
         }
         return nir_src_for_ssa(nir_load_deref(&c->build, deref));
      }
      UNREACHABLE("unsupported output read");
      break;""",
        "TGSI_FILE_OUTPUT TCS output read",
    )

    # 5. Barrier memory_modes: nir_var_shader_out for TCS control-point sync.
    text = _replace_once(
        text,
        """static void
ttn_barrier(nir_builder *b)
{
   nir_barrier(b, .execution_scope = SCOPE_WORKGROUP);
}""",
        """static void
ttn_barrier(nir_builder *b)
{
   nir_variable_mode modes =
      (b->shader->info.stage == MESA_SHADER_TESS_CTRL) ? nir_var_shader_out
                                                       : nir_var_mem_shared;
   nir_barrier(b, .execution_scope = SCOPE_WORKGROUP,
                  .memory_scope = SCOPE_WORKGROUP,
                  .memory_semantics = NIR_MEMORY_ACQ_REL,
                  .memory_modes = modes);
}""",
        "ttn_barrier TCS memory_modes",
    )

    # 6. ttn_tcs_store_outputs helper + EMIT/ENDPRIM handling.
    text = _replace_once(
        text,
        """static void
ttn_emit_instruction(struct ttn_compile *c)""",
        """static void ttn_tcs_store_outputs(struct ttn_compile *c, bool patch_only);
static void ttn_add_output_stores(struct ttn_compile *c);

static void
ttn_emit_instruction(struct ttn_compile *c)""",
        "forward declarations before ttn_emit_instruction",
    )

    text = _replace_once(
        text,
        """   case TGSI_OPCODE_BARRIER:
      ttn_barrier(b);
      break;""",
        """   case TGSI_OPCODE_BARRIER:
      ttn_barrier(b);
      break;

   case TGSI_OPCODE_EMIT:
   case TGSI_OPCODE_ENDPRIM:
      if (c->scan->processor == MESA_SHADER_TESS_CTRL) {
         ttn_tcs_store_outputs(c, tgsi_op == TGSI_OPCODE_ENDPRIM);
      } else if (tgsi_op == TGSI_OPCODE_EMIT) {
         ttn_add_output_stores(c);
         nir_emit_vertex(b, .stream_id = 0);
      } else {
         nir_end_primitive(b, .stream_id = 0);
      }
      break;""",
        "TGSI_OPCODE_EMIT/ENDPRIM dispatch",
    )

    # Place ttn_tcs_store_outputs right before ttn_add_output_stores and guard ttn_add_output_stores for TCS.
    text = _replace_once(
        text,
        """static void
ttn_add_output_stores(struct ttn_compile *c)
{
   nir_builder *b = &c->build;""",
        """static void
ttn_tcs_store_outputs(struct ttn_compile *c, bool patch_only)
{
   nir_builder *b = &c->build;

   for (int i = 0; i < b->shader->num_outputs; i++) {
      nir_variable *var = c->outputs[i];
      if (!var || (bool)var->data.patch != patch_only)
         continue;

      nir_def *store_value =
         nir_build_load_reg(b, 4, 32, c->output_regs[i].reg,
                            .base = c->output_regs[i].offset);

      nir_deref_instr *deref = nir_build_deref_var(b, var);
      if (c->output_per_vertex[i]) {
         deref = nir_build_deref_array(b, deref, nir_load_invocation_id(b));
         nir_store_deref(b, deref, store_value, 0xf);
      } else if (var->data.location == VARYING_SLOT_TESS_LEVEL_OUTER ||
                 var->data.location == VARYING_SLOT_TESS_LEVEL_INNER) {
         unsigned n = (var->data.location == VARYING_SLOT_TESS_LEVEL_OUTER) ? 4 : 2;
         if (var->data.compact) {
            for (unsigned j = 0; j < n; j++) {
               nir_deref_instr *comp_deref = nir_build_deref_array_imm(b, deref, j);
               nir_store_deref(b, comp_deref, nir_channel(b, store_value, j), 0x1);
            }
         } else {
            uint32_t mask = BITFIELD_MASK(n);
            nir_store_deref(b, deref, nir_channels(b, store_value, mask), mask);
         }
      } else {
         nir_store_deref(b, deref, store_value, 0xf);
      }
   }
}

static void
ttn_add_output_stores(struct ttn_compile *c)
{
   nir_builder *b = &c->build;

   if (b->shader->info.stage == MESA_SHADER_TESS_CTRL)
      return;""",
        "ttn_tcs_store_outputs and ttn_add_output_stores TCS guard",
    )

    # 7. Properties and per_vertex allocations in ttn_compile_init().
    text = _replace_once(
        text,
        """      case TGSI_PROPERTY_LEGACY_MATH_RULES:
         s->info.use_legacy_math_rules = value;
         break;
      default:
         if (value) {
            fprintf(stderr, "tgsi_to_nir: unhandled TGSI property %u = %u\\n",
                    i, value);
            UNREACHABLE("unhandled TGSI property");
         }
      }
   }

   s->info.api_subgroup_size_draw_uniform = s->info.stage != MESA_SHADER_COMPUTE;

   if (s->info.stage == MESA_SHADER_COMPUTE &&
       (!s->info.workgroup_size[0] ||
        !s->info.workgroup_size[1] ||
        !s->info.workgroup_size[2]))
      s->info.workgroup_size_variable = true;

   c->inputs = rzalloc_array(c, struct nir_variable *, s->num_inputs);
   c->outputs = rzalloc_array(c, struct nir_variable *, s->num_outputs);""",
        """      case TGSI_PROPERTY_LEGACY_MATH_RULES:
         s->info.use_legacy_math_rules = value;
         break;
      case TGSI_PROPERTY_GS_INPUT_PRIM:
         if (s->info.stage == MESA_SHADER_GEOMETRY) {
            s->info.gs.input_primitive = value;
            unsigned v = mesa_vertices_per_prim(value);
            s->info.gs.vertices_in = v ? v : 3;
         }
         break;
      case TGSI_PROPERTY_GS_OUTPUT_PRIM:
         if (s->info.stage == MESA_SHADER_GEOMETRY)
            s->info.gs.output_primitive = value;
         break;
      case TGSI_PROPERTY_GS_MAX_OUTPUT_VERTICES:
         if (s->info.stage == MESA_SHADER_GEOMETRY)
            s->info.gs.vertices_out = value;
         break;
      case TGSI_PROPERTY_GS_INVOCATIONS:
         if (s->info.stage == MESA_SHADER_GEOMETRY)
            s->info.gs.invocations = MAX2(value, 1);
         break;
      case TGSI_PROPERTY_TCS_VERTICES_OUT:
         if (s->info.stage == MESA_SHADER_TESS_CTRL)
            s->info.tess.tcs_vertices_out = value;
         break;
      case TGSI_PROPERTY_TES_PRIM_MODE:
         if (s->info.stage == MESA_SHADER_TESS_CTRL ||
             s->info.stage == MESA_SHADER_TESS_EVAL) {
            s->info.tess._primitive_mode =
               (value == MESA_PRIM_LINES) ? TESS_PRIMITIVE_ISOLINES :
               (value == MESA_PRIM_QUADS) ? TESS_PRIMITIVE_QUADS :
                                            TESS_PRIMITIVE_TRIANGLES;
         }
         break;
      case TGSI_PROPERTY_TES_SPACING:
         if (s->info.stage == MESA_SHADER_TESS_CTRL ||
             s->info.stage == MESA_SHADER_TESS_EVAL) {
            s->info.tess.spacing =
               (value == PIPE_TESS_SPACING_FRACTIONAL_ODD)  ? TESS_SPACING_FRACTIONAL_ODD :
               (value == PIPE_TESS_SPACING_FRACTIONAL_EVEN) ? TESS_SPACING_FRACTIONAL_EVEN :
                                                              TESS_SPACING_EQUAL;
         }
         break;
      case TGSI_PROPERTY_TES_VERTEX_ORDER_CW:
         if (s->info.stage == MESA_SHADER_TESS_CTRL ||
             s->info.stage == MESA_SHADER_TESS_EVAL)
            s->info.tess.ccw = !value;
         break;
      case TGSI_PROPERTY_TES_POINT_MODE:
         if (s->info.stage == MESA_SHADER_TESS_CTRL ||
             s->info.stage == MESA_SHADER_TESS_EVAL)
            s->info.tess.point_mode = (value != 0);
         break;
      default:
         if (value) {
            fprintf(stderr, "tgsi_to_nir: unhandled TGSI property %u = %u\\n",
                    i, value);
            UNREACHABLE("unhandled TGSI property");
         }
      }
   }

   if (s->info.stage == MESA_SHADER_GEOMETRY && s->info.gs.invocations == 0)
      s->info.gs.invocations = 1;
   if (s->info.stage == MESA_SHADER_TESS_EVAL &&
       s->info.tess.spacing == TESS_SPACING_UNSPECIFIED)
      s->info.tess.spacing = TESS_SPACING_EQUAL;

   s->info.api_subgroup_size_draw_uniform = s->info.stage != MESA_SHADER_COMPUTE;

   if (s->info.stage == MESA_SHADER_COMPUTE &&
       (!s->info.workgroup_size[0] ||
        !s->info.workgroup_size[1] ||
        !s->info.workgroup_size[2]))
      s->info.workgroup_size_variable = true;

   c->inputs = rzalloc_array(c, struct nir_variable *, s->num_inputs);
   c->outputs = rzalloc_array(c, struct nir_variable *, s->num_outputs);
   c->input_per_vertex = rzalloc_array(c, bool, s->num_inputs + 1);
   c->output_per_vertex = rzalloc_array(c, bool, s->num_outputs + 1);""",
        "ttn_compile_init properties and per_vertex allocations",
    )

    return text
