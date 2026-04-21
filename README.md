This repo contains the files used the IISc E0 361 course in January 2026. This repo also contains the questions and answers which were asked as part of the assessment. 

The course website is: https://dsl.cds.iisc.ac.in/~course/TIDS/TIDS.html

The following research papers were read and discussed:

1. Goetz Graefe and William J. McKenna. 1993. The Volcano Optimizer Generator: Extensibility and Efficient Search. In Proceedings of the Ninth International Conference on Data Engineering. IEEE Computer Society, USA, 209–218.
2. Surajit Chaudhuri. 2009. Query optimizers: time to rethink the contract? In Proceedings of the 2009 ACM SIGMOD International Conference on Management of data (SIGMOD '09). Association for Computing Machinery, New York, NY, USA, 961–968. https://doi.org/10.1145/1559845.1559955
3. *Guido Moerkotte, Thomas Neumann, and Gabriele Steidl. 2009. Preventing bad plans by bounding the impact of cardinality estimation errors. Proc. VLDB Endow. 2, 1 (August 2009), 982–993. https://doi.org/10.14778/1687627.1687738
4. Thomas Neumann and Bernhard Radke. 2018. Adaptive Optimization of Very Large Join Queries. In Proceedings of the 2018 International Conference on Management of Data (SIGMOD '18). Association for Computing Machinery, New York, NY, USA, 677–692. https://doi.org/10.1145/3183713.3183733
5. Riccardo Mancini, Srinivas Karthik, Bikash Chandra, Vasilis Mageirakos, and Anastasia Ailamaki. 2022. Efficient Massively Parallel Join Optimization for Large Queries. In Proceedings of the 2022 International Conference on Management of Data (SIGMOD '22). Association for Computing Machinery, New York, NY, USA, 122–135. https://doi.org/10.1145/3514221.3517871
6. Renata Borovica-Gajic, Stratos Idreos, Anastasia Ailamaki, Marcin Zukowski, and Campbell Fraser. 2018. Smooth Scan: robust access path selection without cardinality estimation. The VLDB Journal 27, 4 (August    2018), 521–545. https://doi.org/10.1007/s00778-018-0507-8
7. *Boncz, P. A., Zukowski, M., & Nes, N. (2005, January). MonetDB/X100: Hyper-Pipelining Query Execution. In Cidr (Vol. 5, pp. 225-237).
8. Thomas Neumann. 2011. Efficiently compiling efficient query plans for modern hardware. Proc. VLDB Endow. 4, 9 (June 2011), 539–550. https://doi.org/10.14778/2002938.2002940
9. Gurmeet Singh Manku and Rajeev Motwani. 2002. Approximate frequency counts over data streams. In Proceedings of the 28th international conference on Very Large Data Bases (VLDB '02). VLDB Endowment, 346–357.
10. Karthik Ramachandra, Kwanghyun Park, K. Venkatesh Emani, Alan Halverson, César Galindo-Legaria, and Conor Cunningham. 2017. Froid: optimization of imperative programs in a relational database. Proc. VLDB Endow. 11, 4 (December 2017), 432–444. https://doi.org/10.1145/3186728.3164140
11. Kapil Khurana and Jayant R. Haritsa. 2021. Shedding Light on Opaque Application Queries. In Proceedings of the 2021 International Conference on Management of Data (SIGMOD '21). Association for Computing Machinery, New York, NY, USA, 912–924. https://doi.org/10.1145/3448016.3457252
12. Thomas Brinkhoff, Hans-Peter Kriegel, and Bernhard Seeger. 1993. Efficient processing of spatial joins using R-trees. In Proceedings of the 1993 ACM SIGMOD international conference on Management of data (SIGMOD '93). Association for Computing Machinery, New York, NY, USA, 237–246. https://doi.org/10.1145/170035.170075
13. *Stefan Berchtold, Christian Böhm, and Hans-Peter Kriegal. 1998. The pyramid-technique: towards breaking the curse of dimensionality. In Proceedings of the 1998 ACM SIGMOD international conference on Management of data (SIGMOD '98). Association for Computing Machinery, New York, NY, USA, 142–153. https://doi.org/10.1145/276304.276318
14. Nicolas Bruno and Surajit Chaudhuri. 2005. Automatic physical database tuning: a relaxation-based approach. In Proceedings of the 2005 ACM SIGMOD international conference on Management of data (SIGMOD '05). Association for Computing Machinery, New York, NY, USA, 227–238. https://doi.org/10.1145/1066157.1066184

The annotated versions of these papers will be available on request. Drop an email to suhaskamath@iisc.ac.in if required. Papers marked with * are the ones which I presented. My presentations are also in this repo.

The following paper was given for review:

Anthony Kleerekoper, Javier Navaridas and Mikel Lujan. 2019. Can the Optimizer Cost be Used to Predict Query Execution Times?. (Unpublished). https://arxiv.org/abs/1905.00774

My review for the above paper is in this repo.

The following papers were part of the reading list, but had to be omitted due to shortage of time:

1. Tim Kraska, Alex Beutel, Ed H. Chi, Jeffrey Dean, and Neoklis Polyzotis. 2018. The Case for Learned Index Structures. In Proceedings of the 2018 International Conference on Management of Data (SIGMOD '18). Association for Computing Machinery, New York, NY, USA, 489–504. https://doi.org/10.1145/3183713.3196909
2. Quoc Trung Tran, Chee-Yong Chan, and Srinivasan Parthasarathy. 2014. Query reverse engineering. The VLDB Journal 23, 5 (October   2014), 721–746. https://doi.org/10.1007/s00778-013-0349-3
3. Binnig, Carsten & Kossmann, Donald & Lo, Eric. (2007). Reverse Query Processing. Proceedings - International Conference on Data Engineering. 506-515. 10.1109/ICDE.2007.367896. 
4. Shetal Shah, S. Sudarshan, Suhas Kajbaje, Sandeep Patidar, Bhanu Pratap Gupta, and Devang Vira. 2011. Generating test data for killing SQL mutants: A constraint-based approach. In Proceedings of the 2011 IEEE 27th International Conference on Data Engineering (ICDE '11). IEEE Computer Society, USA, 1175–1186. https://doi.org/10.1109/ICDE.2011.5767876
5. Muhammad El-Hindi, Carsten Binnig, Arvind Arasu, Donald Kossmann, and Ravi Ramamurthy. 2019. BlockchainDB: a shared database on blockchains. Proc. VLDB Endow. 12, 11 (July 2019), 1597–1609. https://doi.org/10.14778/3342263.3342636
6. Amir Gilad, Shweta Patwa, and Ashwin Machanavajjhala. 2021. Synthesizing Linked Data Under Cardinality and Integrity Constraints. In Proceedings of the 2021 International Conference on Management of Data (SIGMOD '21). Association for Computing Machinery, New York, NY, USA, 619–631. https://doi.org/10.1145/3448016.3457242
7. Yuming Li, Rong Zhang, Xiaoyan Yang, Zhenjie Zhang, and Aoying Zhou. 2018. Touchstone: generating enormous query-aware test databases. In Proceedings of the 2018 USENIX Conference on Usenix Annual Technical Conference (USENIX ATC '18). USENIX Association, USA, 575–586.
8. Sudip Roy, Lucja Kot and Christoph Koch. 2013. Quantum Databases. In Proceedings of the 2013 Conference on Innovative Data Systems Research (CIDR '13).

For the experimental evaluation given in the slides, and to answer the questions, I have written several scripts. These scripts can be found in the /TIDS_Script directory.