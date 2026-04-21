#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <string.h>

// Define the struct for the hash map (as implied in the paper)
struct entry {
    char returnflag;
    char linestatus;
    float sum_qty;
    float sum_base_price;
    float sum_disc_price;
    float sum_charge;
    float count_order;
    int valid; // Marker to check if slot is used
};

// The Hand-Coded Query 1 Function
void Q1_handcoded(
    int count,
    char* l_returnflag,
    char* l_linestatus,
    float* l_quantity,
    float* l_extendedprice,
    float* l_discount,
    float* l_tax,
    int* l_shipdate
) {
    // A simple hash map (size 256 for demonstration)
    struct entry map[256];
    memset(map, 0, sizeof(map));

    clock_t start = clock();

    // --- THE CORE LOOP (The part from the paper) ---
    for (int i = 0; i < count; i++) {
        // FILTER: l_shipdate <= date '1998-09-02' (integer representation)
        if (l_shipdate[i] <= 19980902) { 

            // HASH: Simple bitwise hash
            int hash = (l_returnflag[i] ^ l_linestatus[i]) & 0xFF;
            struct entry* e = &map[hash];

            // AGGREGATE
            e->valid = 1;
            e->returnflag = l_returnflag[i];
            e->linestatus = l_linestatus[i];
            e->sum_qty += l_quantity[i];
            e->sum_base_price += l_extendedprice[i];
            
            float disc_price = l_extendedprice[i] * (1.0f - l_discount[i]);
            e->sum_disc_price += disc_price;
            
            // Note: Keeping the paper's "logic error" (subtracting tax) for authenticity
            e->sum_charge += disc_price * (1.0f - l_tax[i]); 
            e->count_order++;
        }
    }
    // -----------------------------------------------

    clock_t end = clock();
    double time_spent = (double)(end - start) / CLOCKS_PER_SEC;

    printf("Processed %d rows in %.4f seconds.\n", count, time_spent);
    printf("Speed: %.2f Million rows/sec\n\n", (count / 1000000.0) / time_spent);

    // Print one result to verify it worked
    for(int i=0; i<256; i++) {
        if(map[i].valid) {
            printf("Result [Flag: %c, Status: %c]: SumQty=%.0f, Count=%.0f\n", 
                   map[i].returnflag, map[i].linestatus, map[i].sum_qty, map[i].count_order);
            break; // Just print the first valid one found
        }
    }
}

int main() {
    int ROWS = 6000000; // 6 Million Rows, corresponding with TPCH 1GB
    printf("Generating %d rows of random data...\n", ROWS);

    // Allocate memory (Simulating Column-Store Arrays)
    char* l_returnflag = malloc(ROWS * sizeof(char));
    char* l_linestatus = malloc(ROWS * sizeof(char));
    float* l_quantity = malloc(ROWS * sizeof(float));
    float* l_extendedprice = malloc(ROWS * sizeof(float));
    float* l_discount = malloc(ROWS * sizeof(float));
    float* l_tax = malloc(ROWS * sizeof(float));
    int* l_shipdate = malloc(ROWS * sizeof(int));

    // Fill with dummy data
    srand(time(0));
    for (int i = 0; i < ROWS; i++) {
        l_returnflag[i] = 'A' + (rand() % 3);       // A, B, or C
        l_linestatus[i] = 'F' + (rand() % 3);       // F, G, or H
        l_quantity[i] = (float)(rand() % 50);
        l_extendedprice[i] = (float)(rand() % 1000);
        l_discount[i] = 0.05f;
        l_tax[i] = 0.08f;
        // Random date between 1998-01-01 and 1998-12-31
        l_shipdate[i] = 19980000 + (rand() % 1200) + 1; 
    }

    printf("Data generated. Running Query...\n");
    Q1_handcoded(ROWS, l_returnflag, l_linestatus, l_quantity, 
                 l_extendedprice, l_discount, l_tax, l_shipdate);

    // Cleanup
    free(l_returnflag); free(l_linestatus); free(l_quantity);
    free(l_extendedprice); free(l_discount); free(l_tax); free(l_shipdate);

    return 0;
}