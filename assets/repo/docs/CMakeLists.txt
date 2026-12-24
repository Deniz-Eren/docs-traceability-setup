##
# @file     CMakeLists.txt
# @brief    Build Sphinx traceability documentation and run CTest checks
#
# @copyright
# {{FILE_HEADER_01}}
# {{FILE_HEADER_02}}
#

cmake_minimum_required(VERSION 3.20)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project({{PROJECT_NAME}}_docs LANGUAGES NONE)
    get_filename_component(
        DOCS_REPO_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/.." ABSOLUTE
    )
else()
    set(DOCS_REPO_ROOT "${CMAKE_SOURCE_DIR}")
endif()

include(CTest)
enable_testing()

option(
    DOCS_AUTO_INSTALL
    "Create build/docs/venv and install Python doc dependencies if missing"
    {{DOCS_AUTO_INSTALL_CMAKE}}
)

set(DOCS_BUILD_DIR "${CMAKE_BINARY_DIR}/docs")
set(DOCS_SPHINX_CONFIG "${DOCS_REPO_ROOT}/config/sphinx")
set(DOCS_DOCTREES_DIR "${DOCS_BUILD_DIR}/doctrees")
set(DOCS_HTML_DIR "${DOCS_BUILD_DIR}/html")
set(DOCS_NEEDS_DIR "${DOCS_BUILD_DIR}/needs")
set(DOCS_NEEDS_JSON "${DOCS_NEEDS_DIR}/needs.json")
set(DOCS_PYTHON_MANIFEST "${DOCS_REPO_ROOT}/{{PYTHON_MANIFEST}}")

set(DOCS_PYTHON "")
if(EXISTS "${DOCS_REPO_ROOT}/.venv/bin/python")
    set(DOCS_PYTHON "${DOCS_REPO_ROOT}/.venv/bin/python")
elseif(DOCS_AUTO_INSTALL)
    find_package(Python3 3.11 REQUIRED COMPONENTS Interpreter)
    set(DOCS_VENV_DIR "${DOCS_BUILD_DIR}/venv")
    if(NOT EXISTS "${DOCS_VENV_DIR}/bin/python")
        message(STATUS "Creating documentation venv in ${DOCS_VENV_DIR}")
        execute_process(
            COMMAND "${Python3_EXECUTABLE}" -m venv "${DOCS_VENV_DIR}"
            RESULT_VARIABLE _venv_rc
        )
        if(NOT _venv_rc EQUAL 0)
            message(FATAL_ERROR "Failed to create venv in ${DOCS_VENV_DIR}")
        endif()
        execute_process(
            COMMAND
                "${DOCS_VENV_DIR}/bin/python" -m pip install
                -r "${DOCS_PYTHON_MANIFEST}"
            RESULT_VARIABLE _pip_rc
        )
        if(NOT _pip_rc EQUAL 0)
            message(
                FATAL_ERROR
                "Failed to install dependencies from ${DOCS_PYTHON_MANIFEST}"
            )
        endif()
    endif()
    set(DOCS_PYTHON "${DOCS_VENV_DIR}/bin/python")
else()
    find_package(Python3 3.11 REQUIRED COMPONENTS Interpreter)
    set(DOCS_PYTHON "${Python3_EXECUTABLE}")
endif()

execute_process(
    COMMAND
        "${DOCS_PYTHON}" -c
        "import sphinx, sphinx_needs, myst_parser"
    RESULT_VARIABLE _import_rc
    ERROR_VARIABLE _import_err
)
if(NOT _import_rc EQUAL 0)
    message(
        FATAL_ERROR
        "Missing documentation packages in ${DOCS_PYTHON}.\n"
        "Install them with:\n"
        "  python3 -m venv .venv && "
        ".venv/bin/pip install -r ${DOCS_PYTHON_MANIFEST}\n"
        "Or configure with -DDOCS_AUTO_INSTALL=ON.\n"
        "Details: ${_import_err}"
    )
endif()

set(DOCS_DOXYGEN_MODE "{{DOXYGEN_MODE}}")
set(DOCS_DOXYGEN_OUTPUT_DIR "{{DOXYGEN_OUTPUT_DIR}}")
if(IS_ABSOLUTE "${DOCS_DOXYGEN_OUTPUT_DIR}")
    set(DOCS_DOXYGEN_DIR "${DOCS_DOXYGEN_OUTPUT_DIR}")
else()
    set(DOCS_DOXYGEN_DIR "${DOCS_BUILD_DIR}/${DOCS_DOXYGEN_OUTPUT_DIR}")
endif()
set(DOCS_DOXYGEN_HTML_DIR "${DOCS_DOXYGEN_DIR}/html")
set(DOCS_DOXYGEN_TAGFILE "${DOCS_DOXYGEN_DIR}/doxygen.tag")
set(DOCS_DOXYGEN_DOXYFILE "${DOCS_DOXYGEN_DIR}/Doxyfile")
set(DOCS_DOXYGEN_LINK_MAP "${DOCS_BUILD_DIR}/doxygen-links.json")

set(DOCS_DOXYGEN_ENABLED FALSE)
if(DOCS_DOXYGEN_MODE STREQUAL "on")
    find_program(DOXYGEN_EXECUTABLE doxygen REQUIRED)
    set(DOCS_DOXYGEN_ENABLED TRUE)
elseif(DOCS_DOXYGEN_MODE STREQUAL "auto")
    find_program(DOXYGEN_EXECUTABLE doxygen)
    if(DOXYGEN_EXECUTABLE)
        set(DOCS_DOXYGEN_ENABLED TRUE)
    endif()
elseif(NOT DOCS_DOXYGEN_MODE STREQUAL "off")
    message(FATAL_ERROR "Invalid DOCS_DOXYGEN_MODE: ${DOCS_DOXYGEN_MODE}")
endif()

if(DOCS_DOXYGEN_ENABLED)
    find_program(DOT_EXECUTABLE dot)
    if(DOT_EXECUTABLE)
        set(DOXYGEN_HAVE_DOT "YES")
    else()
        set(DOXYGEN_HAVE_DOT "NO")
    endif()
    set(DOXYGEN_PROJECT_NAME "{{PROJECT_NAME}}")
    set(DOXYGEN_INPUT "${DOCS_REPO_ROOT}")
    string(
        CONCAT DOXYGEN_EXCLUDE
        "${DOCS_BUILD_DIR} ${DOCS_REPO_ROOT}/.venv "
        "${DOCS_REPO_ROOT}/.git ${DOCS_REPO_ROOT}/docs"
    )
    set(DOXYGEN_OUTPUT_DIRECTORY "${DOCS_DOXYGEN_DIR}")
    set(DOXYGEN_TAGFILE "${DOCS_DOXYGEN_TAGFILE}")
    set(DOXYGEN_STRIP_FROM_PATH "${DOCS_REPO_ROOT}")
    file(MAKE_DIRECTORY "${DOCS_DOXYGEN_DIR}")
    configure_file(
        "${DOCS_REPO_ROOT}/config/doxygen/Doxyfile.in"
        "${DOCS_DOXYGEN_DOXYFILE}"
        @ONLY
    )
    add_custom_target(
        docs-doxygen
        COMMAND "${DOXYGEN_EXECUTABLE}" "${DOCS_DOXYGEN_DOXYFILE}"
        WORKING_DIRECTORY "${DOCS_REPO_ROOT}"
        COMMENT "Building Doxygen HTML and tagfile"
        VERBATIM
    )
    add_custom_target(
        docs-doxygen-links
        COMMAND
            "${DOCS_PYTHON}"
            "${DOCS_REPO_ROOT}/tools/traceability/doxygen_tagfile_to_links.py"
            --tagfile "${DOCS_DOXYGEN_TAGFILE}"
            --output "${DOCS_DOXYGEN_LINK_MAP}"
        DEPENDS docs-doxygen
        WORKING_DIRECTORY "${DOCS_REPO_ROOT}"
        COMMENT "Converting Doxygen tagfile to source link map"
        VERBATIM
    )
endif()

add_custom_target(
    docs
    ALL
    COMMAND
        "${DOCS_PYTHON}" -m sphinx
        -b html -W --keep-going
        -c "${DOCS_SPHINX_CONFIG}"
        -d "${DOCS_DOCTREES_DIR}"
        "${CMAKE_CURRENT_SOURCE_DIR}"
        "${DOCS_HTML_DIR}"
    WORKING_DIRECTORY "${DOCS_REPO_ROOT}"
    COMMENT "Building Sphinx traceability HTML documentation"
    VERBATIM
)

add_custom_target(
    docs-needs
    COMMAND
        "${DOCS_PYTHON}" -m sphinx
        -b needs -W --keep-going
        -c "${DOCS_SPHINX_CONFIG}"
        -d "${DOCS_DOCTREES_DIR}"
        "${CMAKE_CURRENT_SOURCE_DIR}"
        "${DOCS_NEEDS_DIR}"
    WORKING_DIRECTORY "${DOCS_REPO_ROOT}"
    COMMENT "Exporting Sphinx-Needs model to ${DOCS_NEEDS_JSON}"
    VERBATIM
)

if(DOCS_DOXYGEN_ENABLED)
    add_dependencies(docs docs-doxygen-links)
    add_dependencies(docs-needs docs-doxygen-links)
endif()

set_property(
    DIRECTORY
    APPEND
    PROPERTY ADDITIONAL_CLEAN_FILES "${DOCS_BUILD_DIR}"
)

add_test(
    NAME traceability.unit
    COMMAND
        "${DOCS_PYTHON}" -m unittest discover
        -s "${DOCS_REPO_ROOT}/tests/traceability"
    WORKING_DIRECTORY "${DOCS_REPO_ROOT}"
)
set_tests_properties(
    traceability.unit
    PROPERTIES LABELS "traceability;docs"
)

add_test(
    NAME docs.html
    COMMAND
        "${DOCS_PYTHON}" -m sphinx
        -b html -W --keep-going
        -c "${DOCS_SPHINX_CONFIG}"
        -d "${DOCS_DOCTREES_DIR}"
        "${CMAKE_CURRENT_SOURCE_DIR}"
        "${DOCS_HTML_DIR}"
    WORKING_DIRECTORY "${DOCS_REPO_ROOT}"
)
set_tests_properties(
    docs.html
    PROPERTIES LABELS "traceability;docs"
)

add_test(
    NAME docs.needs
    COMMAND
        "${DOCS_PYTHON}" -m sphinx
        -b needs -W --keep-going
        -c "${DOCS_SPHINX_CONFIG}"
        -d "${DOCS_DOCTREES_DIR}"
        "${CMAKE_CURRENT_SOURCE_DIR}"
        "${DOCS_NEEDS_DIR}"
    WORKING_DIRECTORY "${DOCS_REPO_ROOT}"
)
set_tests_properties(
    docs.needs
    PROPERTIES LABELS "traceability;docs"
)

add_test(
    NAME docs.audit
    COMMAND
        "${DOCS_PYTHON}"
        "${DOCS_REPO_ROOT}/tools/traceability/check_needs_audit.py"
        --needs-json "${DOCS_NEEDS_JSON}"
    WORKING_DIRECTORY "${DOCS_REPO_ROOT}"
)
set_tests_properties(
    docs.audit
    PROPERTIES
        DEPENDS docs.needs
        LABELS "traceability;docs"
)

if(DOCS_DOXYGEN_ENABLED)
    add_test(
        NAME docs.doxygen
        COMMAND "${DOXYGEN_EXECUTABLE}" "${DOCS_DOXYGEN_DOXYFILE}"
        WORKING_DIRECTORY "${DOCS_REPO_ROOT}"
    )
    set_tests_properties(
        docs.doxygen
        PROPERTIES
            FIXTURES_SETUP docs_doxygen
            LABELS "traceability;docs"
    )
    add_test(
        NAME docs.doxygen.links
        COMMAND
            "${DOCS_PYTHON}"
            "${DOCS_REPO_ROOT}/tools/traceability/doxygen_tagfile_to_links.py"
            --tagfile "${DOCS_DOXYGEN_TAGFILE}"
            --output "${DOCS_DOXYGEN_LINK_MAP}"
        WORKING_DIRECTORY "${DOCS_REPO_ROOT}"
    )
    set_tests_properties(
        docs.doxygen.links
        PROPERTIES
            FIXTURES_REQUIRED docs_doxygen
            FIXTURES_SETUP docs_doxygen_links
            LABELS "traceability;docs"
    )
    set_tests_properties(
        docs.html docs.needs docs.audit
        PROPERTIES FIXTURES_REQUIRED docs_doxygen_links
    )
endif()
