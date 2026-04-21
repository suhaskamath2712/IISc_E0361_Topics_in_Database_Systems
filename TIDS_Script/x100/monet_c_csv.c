#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <string.h>

// --- STRUCTURES & CORE LOGIC (Same as before) ---
struct entry {
    char returnflag;
    char linestatus;
    float sum_qty;
    float sum_base_price;
    float sum_disc_price;
    float sum_charge;
    float count_order;
    int valid;
};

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
    struct entry map[256];
    memset(map, 0, sizeof(map));

    // START TIMER (Only measuring the calculation, not the disk load)
    clock_t start = clock();

    for (int i = 0; i < count; i++) {
        if (l_shipdate[i] <= 19980902) { 
            int hash = (l_returnflag[i] ^ l_linestatus[i]) & 0xFF;
            struct entry* e = &map[hash];

            e->valid = 1;
            e->returnflag = l_returnflag[i];
            e->linestatus = l_linestatus[i];
            e->sum_qty += l_quantity[i];
            e->sum_base_price += l_extendedprice[i];
            
            float disc_price = l_extendedprice[i] * (1.0f - l_discount[i]);
            e->sum_disc_price += disc_price;
            e->sum_charge += disc_price * (1.0f + l_tax[i]);
            e->count_order++;
        }
    }

    clock_t end = clock();
    double time_spent = (double)(end - start) / CLOCKS_PER_SEC;
    
    printf("\n--- EXECUTION REPORT ---\n");
    printf("Query Logic Time: %.4f seconds\n", time_spent);
    printf("Throughput:       %.2f Million rows/sec\n", (count / 1000000.0) / time_spent);

    // Print first valid result to verify correctness
    for(int i=0; i<256; i++) {
        if(map[i].valid) {
            printf("Sample Result:    Flag=%c, Status=%c, SumQty=%.0f\n", 
                   map[i].returnflag, map[i].linestatus, map[i].sum_qty);
            break; 
        }
    }
}

// --- NEW MAIN FUNCTION TO READ FILE ---
int main() {
    // 1. Estimate Row Count (TPC-H 1GB is roughly 6 million lines)
    // We allocate a bit more to be safe.
    int MAX_ROWS = 6100000; 
    
    printf("Allocating memory for %d rows...\n", MAX_ROWS);
    char* l_returnflag = malloc(MAX_ROWS * sizeof(char));
    char* l_linestatus = malloc(MAX_ROWS * sizeof(char));
    float* l_quantity = malloc(MAX_ROWS * sizeof(float));
    float* l_extendedprice = malloc(MAX_ROWS * sizeof(float));
    float* l_discount = malloc(MAX_ROWS * sizeof(float));
    float* l_tax = malloc(MAX_ROWS * sizeof(float));
    int* l_shipdate = malloc(MAX_ROWS * sizeof(int));

    if (!l_returnflag) { printf("Memory allocation failed!\n"); return 1; }

    // 2. Open the File
    FILE* file = fopen("lineitem_dump.csv", "r");
    if (!file) {
        printf("Error: Could not open 'lineitem_dump.csv'. Did you run the export?\n");
        return 1;
    }

    printf("Loading data from CSV (this mimics Disk I/O cost)...\n");
    
    int i = 0;
    char line[128]; // Buffer for one line
    
    // 3. Parse CSV Line-by-Line
    // CSV Format: flag,status,qty,price,disc,tax,date
    while (fgets(line, sizeof(line), file) && i < MAX_ROWS) {
        // We use simple sscanf for parsing. 
        // Note: In a production DB, this parsing is highly optimized.
        // Format: char, char, float, float, float, float, int
        // CSV lines look like: N,O,12,1234.56,0.05,0.02,19980902
        
        char r_flag, l_status;
        float qty, price, disc, tax;
        int date;
        
        // This scan assumes no quotes around the characters. 
        // Postgres basic CSV export usually does not quote simple chars/numbers.
        if (sscanf(line, "%c,%c,%f,%f,%f,%f,%d", 
            &r_flag, &l_status, &qty, &price, &disc, &tax, &date) == 7) {
            
            l_returnflag[i] = r_flag;
            l_linestatus[i] = l_status;
            l_quantity[i] = qty;
            l_extendedprice[i] = price;
            l_discount[i] = disc;
            l_tax[i] = tax;
            l_shipdate[i] = date;
            
            i++;
        }
    }
    
    fclose(file);
    printf("Successfully loaded %d rows.\n", i);

    // 4. Run the Query
    Q1_handcoded(i, l_returnflag, l_linestatus, l_quantity, 
                 l_extendedprice, l_discount, l_tax, l_shipdate);

    return 0;
}