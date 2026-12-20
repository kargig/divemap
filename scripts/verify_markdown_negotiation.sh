#!/bin/bash

# Target environment (default to localhost if not provided)
TARGET=${1:-http://localhost}

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

echo -e "${CYAN}======================================================================${NC}"
echo -e "${CYAN}   Divemap Agent Ready Verification Suite                             ${NC}"
echo -e "${CYAN}   Target: $TARGET                                                    ${NC}"
echo -e "${CYAN}======================================================================${NC}"

PASS_COUNT=0
FAIL_COUNT=0

# Function to test an endpoint with detailed assertions
# Usage: test_case <path> <accept_header> <expected_content_type> <test_description> [require_tokens] [require_private_cache]
test_case() {
    local REQ_PATH=$1
    local ACCEPT_HEADER=$2
    local EXPECTED_CT=$3
    local DESC=$4
    local REQUIRE_TOKENS=${5:-false}
    local REQUIRE_PRIVATE_CACHE=${6:-false}

    echo -e "\n${YELLOW}TEST:${NC} $DESC"
    echo -e "      URL: $TARGET$REQ_PATH | Accept: $ACCEPT_HEADER"

    # Fetch headers using GET and follow redirects
    local TEMP_FILE=$(mktemp)
    curl -sSL -X GET -I -H "Accept: $ACCEPT_HEADER" "$TARGET$REQ_PATH" > "$TEMP_FILE"
    
    local HEADERS=$(cat "$TEMP_FILE")
    rm "$TEMP_FILE"

    local STATUS=$(echo "$HEADERS" | grep -i "^HTTP/" | tail -1 | awk '{print $2}')
    local CONTENT_TYPE=$(echo "$HEADERS" | grep -i "^content-type:" | tr -d '\r' | cut -d' ' -f2-)
    local LINK_HEADER=$(echo "$HEADERS" | grep -i "^link:" | tr -d '\r')
    local TOKENS=$(echo "$HEADERS" | grep -i "^x-markdown-tokens:" | tr -d '\r' | awk '{print $2}')
    local CACHE_CONTROL=$(echo "$HEADERS" | grep -i "^cache-control:" | tr -d '\r')

    local TEST_FAILED=0

    # Assertion: HTTP 200
    if [[ "$STATUS" != "200" ]]; then
        echo -e "      [${RED}FAIL${NC}] Expected HTTP 200, got $STATUS"
        TEST_FAILED=1
    fi

    # Assertion: Content-Type
    if [[ ! "$CONTENT_TYPE" =~ "$EXPECTED_CT" ]]; then
        echo -e "      [${RED}FAIL${NC}] Content-Type mismatch."
        echo -e "             Expected: $EXPECTED_CT"
        echo -e "             Got:      $CONTENT_TYPE"
        TEST_FAILED=1
    fi

    # Assertion: Link Header (Critical for agent discovery)
    if [[ -z "$LINK_HEADER" ]]; then
        echo -e "      [${RED}FAIL${NC}] Missing 'Link' header."
        TEST_FAILED=1
    else
        if [[ ! "$LINK_HEADER" =~ "rel=\"service-desc\"" ]]; then
            echo -e "      [${RED}FAIL${NC}] 'Link' header missing 'service-desc' (llms.txt)."
            TEST_FAILED=1
        fi
    fi

    # Assertion: Markdown Tokens
    if [[ "$REQUIRE_TOKENS" == "true" ]]; then
        if [[ -z "$TOKENS" ]]; then
            echo -e "      [${RED}FAIL${NC}] Missing 'x-markdown-tokens' header."
            TEST_FAILED=1
        elif [[ ! "$TOKENS" =~ ^[0-9]+$ ]]; then
            echo -e "      [${RED}FAIL${NC}] 'x-markdown-tokens' is not a number: $TOKENS"
            TEST_FAILED=1
        fi
    fi

    # Assertion: Private Cache (Critical for Cloudflare safety)
    if [[ "$REQUIRE_PRIVATE_CACHE" == "true" ]]; then
        if [[ ! "$CACHE_CONTROL" =~ "private" ]] && [[ ! "$CACHE_CONTROL" =~ "no-store" ]]; then
            echo -e "      [${RED}FAIL${NC}] Insecure Cache-Control for Markdown: $CACHE_CONTROL"
            echo -e "             (Markdown must be private to avoid Cloudflare cache collisions)"
            TEST_FAILED=1
        fi
    fi

    if [[ $TEST_FAILED -eq 0 ]]; then
        echo -e "      [${GREEN}PASS${NC}] Content-Type: $CONTENT_TYPE | Link: OK"
        ((PASS_COUNT++))
    else
        ((FAIL_COUNT++))
    fi
}

# --- TEST SUITE ---

# 1. Root URL Negotiation
test_case "/" "text/markdown" "text/markdown" "Root URL Agent Access" true true
test_case "/" "text/html" "text/html" "Root URL Browser Access" false false

# 2. Deep Link Negotiation (Dive Sites)
test_case "/dive-sites" "text/markdown" "text/markdown" "Dive Sites Catalog Agent Access" true true
test_case "/dive-sites" "text/html" "text/html" "Dive Sites SPA Browser Access" false false

# 3. Deep Link Negotiation (Diving Centers)
test_case "/diving-centers" "text/markdown" "text/markdown" "Centers Catalog Agent Access" true true
test_case "/diving-centers" "text/html" "text/html" "Centers SPA Browser Access" false false

# 4. Deep Link Negotiation (Dives)
test_case "/dives" "text/markdown" "text/markdown" "Dives Catalog Agent Access" true true
test_case "/dives" "text/html" "text/html" "Dives SPA Browser Access" false false

# 5. Invalid Deep Link (should fallback gracefully to llms.txt or homepage markdown)
test_case "/some-invalid-route" "text/markdown" "text/markdown" "Invalid Path Agent Fallback" true true

# 6. Static LLM Discovery Files (Direct Access)
test_case "/llms.txt" "text/plain" "text/plain" "Direct llms.txt Access" false false
test_case "/dive-sites.md" "text/markdown" "text/markdown" "Direct dive-sites.md Access" false false

# 7. API Catalog (RFC 9727)
test_case "/.well-known/api-catalog" "application/linkset+json, application/json, */*" "application/linkset+json" "API Catalog Endpoint" false false

echo -e "\n${YELLOW}TEST:${NC} API Catalog Payload Content"
API_CATALOG_CONTENT=$(curl -sSL -X GET "$TARGET/.well-known/api-catalog")
if echo "$API_CATALOG_CONTENT" | grep -q "linkset" && echo "$API_CATALOG_CONTENT" | grep -q "openapi.json" && echo "$API_CATALOG_CONTENT" | grep -q "service-desc"; then
    echo -e "      [${GREEN}PASS${NC}] Payload contains valid RFC 9727 linkset schema."
    ((PASS_COUNT++))
else
    echo -e "      [${RED}FAIL${NC}] Payload is missing required linkset schema elements."
    ((FAIL_COUNT++))
fi

# 8. OAuth/OIDC Discovery (RFC 8414)
test_case "/.well-known/oauth-authorization-server" "application/json, */*" "application/json" "OAuth Auth Server Metadata" false false

echo -e "\n${YELLOW}TEST:${NC} OAuth Auth Server Payload Content"
OAUTH_AUTH_CONTENT=$(curl -sSL -X GET "$TARGET/.well-known/oauth-authorization-server")
if echo "$OAUTH_AUTH_CONTENT" | grep -q "issuer" && echo "$OAUTH_AUTH_CONTENT" | grep -q "token_endpoint"; then
    echo -e "      [${GREEN}PASS${NC}] Payload contains required RFC 8414 metadata."
    ((PASS_COUNT++))
else
    echo -e "      [${RED}FAIL${NC}] Payload is missing required RFC 8414 metadata."
    ((FAIL_COUNT++))
fi

# 9. OAuth Protected Resource Metadata (RFC 9728)
test_case "/.well-known/oauth-protected-resource" "application/json, */*" "application/json" "OAuth Protected Resource Metadata" false false

echo -e "\n${YELLOW}TEST:${NC} OAuth Protected Resource Payload Content"
OAUTH_RESOURCE_CONTENT=$(curl -sSL -X GET "$TARGET/.well-known/oauth-protected-resource")
if echo "$OAUTH_RESOURCE_CONTENT" | grep -q "resource" && echo "$OAUTH_RESOURCE_CONTENT" | grep -q "authorization_servers"; then
    echo -e "      [${GREEN}PASS${NC}] Payload contains required RFC 9728 metadata."
    ((PASS_COUNT++))
else
    echo -e "      [${RED}FAIL${NC}] Payload is missing required RFC 9728 metadata."
    ((FAIL_COUNT++))
fi

# --- SUMMARY ---
echo -e "\n${CYAN}======================================================================${NC}"
echo -e "   Verification Summary"
echo -e "   Passed: ${GREEN}$PASS_COUNT${NC}"
echo -e "   Failed: ${RED}$FAIL_COUNT${NC}"
echo -e "${CYAN}======================================================================${NC}"

if [ $FAIL_COUNT -eq 0 ]; then
    echo -e "${GREEN}SUCCESS:${NC} All agent-readiness requirements met."
    exit 0
else
    echo -e "${RED}FAILURE:${NC} Some requirements were not met. Check the output above."
    exit 1
fi
