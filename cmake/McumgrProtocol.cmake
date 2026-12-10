include_guard(GLOBAL)

find_package(Python3 REQUIRED COMPONENTS Interpreter)

# Generate MCUmgr IDs, typed CBOR payload code, and protocol documentation.
# Usage: mcumgr_generate(<manifest> [DOCS_OUTPUT_FILE <file>])
# DOCS_OUTPUT_FILE selects one documentation output; .md or .adoc determines
# its format. Relative paths are resolved from the source directory. If omitted,
# both formats are written to ${CMAKE_CURRENT_BINARY_DIR}/generated/docs/.
function(mcumgr_generate manifest)
  set(_generator_script "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/../scripts/mcumgr_gen.py")
  cmake_parse_arguments(ARG "" "DOCS_OUTPUT_FILE" "" ${ARGN})
  if(ARG_UNPARSED_ARGUMENTS OR ARG_KEYWORDS_MISSING_VALUES)
    message(FATAL_ERROR "mcumgr_generate: invalid arguments: ${ARG_UNPARSED_ARGUMENTS} ${ARG_KEYWORDS_MISSING_VALUES}")
  endif()

  get_filename_component(_manifest "${manifest}" ABSOLUTE BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
  get_filename_component(_manifest_name "${manifest}" NAME_WE)
  string(SHA256 _manifest_hash "${_manifest}")
  string(SUBSTRING "${_manifest_hash}" 0 8 _manifest_hash)
  set(_manifest_key "${_manifest_name}_${_manifest_hash}")

  set(_include_dir "${CMAKE_CURRENT_BINARY_DIR}/include")
  set(_ids_header "${_include_dir}/${_manifest_name}_ids.h")
  if(ARG_DOCS_OUTPUT_FILE)
    get_filename_component(_docs_output "${ARG_DOCS_OUTPUT_FILE}" ABSOLUTE BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
    get_filename_component(_docs_dir "${_docs_output}" DIRECTORY)
    set(_docs_outputs "${_docs_output}")
  else()
    set(_docs_dir "${CMAKE_CURRENT_BINARY_DIR}/generated/docs")
    set(_docs_outputs
      "${_docs_dir}/${_manifest_name}.md"
      "${_docs_dir}/${_manifest_name}.adoc")
  endif()
  set(_metadata_dir "${CMAKE_CURRENT_BINARY_DIR}/generated/mcumgr/${_manifest_key}")
  set(_types_file "${_metadata_dir}/entry_types.txt")
  set(_schema_file "${_metadata_dir}/schema_path.txt")
  file(MAKE_DIRECTORY "${_include_dir}" "${_metadata_dir}" "${_docs_dir}")

  execute_process(
    COMMAND "${Python3_EXECUTABLE}" "${_generator_script}"
            "${_manifest}" --output "${_ids_header}"
            --types-output "${_types_file}" --schema-output "${_schema_file}"
    RESULT_VARIABLE _result
    OUTPUT_VARIABLE _stdout
    ERROR_VARIABLE _stderr)
  if(NOT _result EQUAL 0)
    message(FATAL_ERROR "MCUmgr protocol generation failed:\n${_stdout}${_stderr}")
  endif()

  foreach(_docs_output IN LISTS _docs_outputs)
    execute_process(
      COMMAND "${Python3_EXECUTABLE}" "${_generator_script}"
              "${_manifest}" --output "${_docs_output}"
      RESULT_VARIABLE _docs_result
      OUTPUT_VARIABLE _docs_stdout
      ERROR_VARIABLE _docs_stderr)
    if(NOT _docs_result EQUAL 0)
      message(FATAL_ERROR "MCUmgr documentation generation failed for ${_docs_output}:\n${_docs_stdout}${_docs_stderr}")
    endif()
  endforeach()

  file(STRINGS "${_types_file}" _entry_types)
  file(READ "${_schema_file}" _schema)
  string(STRIP "${_schema}" _schema)
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
    "${_manifest}" "${_schema}" "${_generator_script}")
  find_program(_zcbor_executable zcbor REQUIRED)

  set(_generated_dir "${CMAKE_CURRENT_BINARY_DIR}/generated/${_manifest_key}")
  set(_generated_include_dir "${_generated_dir}/include")
  set(_source_dir "${_generated_dir}/src")
  file(MAKE_DIRECTORY "${_generated_include_dir}" "${_source_dir}")
  execute_process(
    COMMAND "${_zcbor_executable}" code --decode --encode --short-names
            -c "${_schema}" -t ${_entry_types}
            --oc "${_source_dir}/${_manifest_name}.c"
            --oh "${_generated_include_dir}/${_manifest_name}.h"
            --oht "${_generated_include_dir}/${_manifest_name}_types.h"
    RESULT_VARIABLE _result
    OUTPUT_VARIABLE _stdout
    ERROR_VARIABLE _stderr)
  if(NOT _result EQUAL 0)
    message(FATAL_ERROR "Zcbor CDDL generation failed:\n${_stdout}${_stderr}")
  endif()

  zephyr_include_directories("${_include_dir}" "${_generated_include_dir}")
  target_sources(app PRIVATE
    "${_source_dir}/${_manifest_name}_decode.c"
    "${_source_dir}/${_manifest_name}_encode.c"
  )
  set(MCUMGR_PROTOCOL_GENERATED_HEADER "${_ids_header}" PARENT_SCOPE)
endfunction()
