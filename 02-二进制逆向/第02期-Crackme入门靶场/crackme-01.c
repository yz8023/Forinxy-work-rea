/* Forinxy-work-rea 第01期靶场：crackme-01
 * 一个入门级注册校验程序，学员需通过自主逆向分析找出正确口令。 */
#include <stdio.h>
#include <string.h>

static const unsigned char enc_pw[] = {60,53,40,51,52,34,35,119,40,63,59,119,104,106,104,108};
static const unsigned char key = 0x5A;
static const char flag[] = "FLAG{crackme01_self_study_wins}";

/* 解码并与口令比对，正确返回 1，错误返回 0 */
static int check(const char *input) {
    unsigned char plain[32];
    int n = sizeof(enc_pw);
    for (int i = 0; i < n; i++) {
        plain[i] = enc_pw[i] ^ key;
    }
    plain[n] = '\0';
    return strcmp(input, (const char *)plain) == 0;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        printf("Usage: %s <password>\n", argv[0]);
        return 1;
    }
    if (check(argv[1])) {
        printf("[+] Welcome, reverse engineer!\n[+] Flag: %s\n", flag);
        return 0;
    }
    printf("[-] Access denied. Wrong password.\n");
    return 1;
}
